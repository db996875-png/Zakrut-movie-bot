
import logging
import re
from urllib.parse import quote_plus

import requests
from telegram import Update
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    filters
)

# ENTER YOUR NEW TELEGRAM BOT TOKEN
BOT_TOKEN = os.getenv("BOT_TOKEN", "")"

# ENTER YOUR OMDb API KEY
OMDB_API_KEY = os.getenv("OMDB_API_KEY", "")

OMDB_URL = "https://www.omdbapi.com/"
TVMAZE_URL = "https://api.tvmaze.com"

logging.basicConfig(level=logging.INFO)


def api_get(url, params=None):
    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def clean_html(text):
    text = re.sub(r"<[^>]*>", "", text or "")
    return text.strip() or "Not available"


def safe(value):
    return str(value) if value and value != "N/A" else "Not available"


def youtube_link(name):
    return "https://www.youtube.com/results?search_query=" + quote_plus(
        name + " official trailer"
    )


def justwatch_link(name):
    return "https://www.justwatch.com/in/search?q=" + quote_plus(name)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "WELCOME TO ZAKRUT MOVIE SERIES BOT!\n\n"
        "Search Movies and Web Series from around the world.\n\n"
        "Bollywood | Hollywood | South Indian | All Languages\n\n"
        "Send any Movie or Series name to search.\n\n"
        "Commands:\n"
        "/movie name - Search Movies\n"
        "/series name - Search Web Series\n"
        "/help - Help"
    )


async def help_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "HOW TO USE:\n\n"
        "1. Send a Movie or Series name.\n"
        "2. Select a result using its number.\n"
        "3. Get available information, poster and links.\n\n"
        "Use /movie or /series to search a specific category."
    )


async def search_all(update, context, query, mode="all"):
    if not query:
        await update.message.reply_text("Please enter a Movie or Series name.")
        return

    msg = await update.message.reply_text("Searching Movies and Series...")

    results = []

    try:
        if mode in ("all", "movie"):
            movie_data = api_get(
                OMDB_URL,
                {
                    "apikey": OMDB_API_KEY,
                    "s": query,
                    "type": "movie"
                }
            )

            if movie_data.get("Response") == "True":
                for item in movie_data.get("Search", [])[:7]:
                    results.append({
                        "type": "movie",
                        "id": item.get("imdbID"),
                        "name": item.get("Title"),
                        "year": item.get("Year")
                    })

        if mode in ("all", "series"):
            series_data = api_get(
                TVMAZE_URL + "/search/shows",
                {"q": query}
            )

            for item in series_data[:7]:
                show = item.get("show", {})
                results.append({
                    "type": "series",
                    "id": show.get("id"),
                    "name": show.get("name"),
                    "year": (show.get("premiered") or "N/A")[:4]
                })

        if not results:
            await msg.edit_text(
                "No results found. Try another title."
            )
            return

        context.user_data["results"] = results

        lines = ["SEARCH RESULTS:\n"]

        for i, item in enumerate(results, 1):
            category = "MOVIE" if item["type"] == "movie" else "SERIES"
            lines.append(
                f'{i}. [{category}] {item["name"]} ({item["year"]})'
            )

        lines.append("\nReply with a number to see full details.")

        await msg.edit_text("\n".join(lines))

    except Exception:
        logging.exception("Search failed")
        await msg.edit_text(
            "Search failed. Check your internet, OMDb API key "
            "and try again."
        )


async def movie_details(update, item):
    data = api_get(
        OMDB_URL,
        {
            "apikey": OMDB_API_KEY,
            "i": item["id"],
            "plot": "full"
        }
    )

    if data.get("Response") != "True":
        await update.message.reply_text("Movie details not found.")
        return

    title = data.get("Title", "Unknown")

    ratings = "\n".join(
        f'{x.get("Source")}: {x.get("Value")}'
        for x in data.get("Ratings", [])
    ) or "Not available"

    message = (
        f"MOVIE DETAILS\n\n"
        f"Title: {safe(title)}\n"
        f"Year: {safe(data.get('Year'))}\n"
        f"Released: {safe(data.get('Released'))}\n"
        f"Runtime: {safe(data.get('Runtime'))}\n"
        f"Genre: {safe(data.get('Genre'))}\n"
        f"Language: {safe(data.get('Language'))}\n"
        f"Country: {safe(data.get('Country'))}\n"
        f"Rated: {safe(data.get('Rated'))}\n"
        f"IMDb Rating: {safe(data.get('imdbRating'))}\n"
        f"IMDb Votes: {safe(data.get('imdbVotes'))}\n"
        f"Other Ratings:\n{ratings}\n\n"
        f"Director: {safe(data.get('Director'))}\n"
        f"Writer: {safe(data.get('Writer'))}\n"
        f"Actors: {safe(data.get('Actors'))}\n"
        f"Production: {safe(data.get('Production'))}\n"
        f"Awards: {safe(data.get('Awards'))}\n"
        f"Box Office: {safe(data.get('BoxOffice'))}\n"
        f"DVD: {safe(data.get('DVD'))}\n"
        f"Website: {safe(data.get('Website'))}\n\n"
        f"STORY:\n{safe(data.get('Plot'))}\n\n"
        f"IMDb Page:\nhttps://www.imdb.com/title/{item['id']}/\n\n"
        f"Trailer Search:\n{youtube_link(title)}\n\n"
        f"India OTT Search:\n{justwatch_link(title)}"
    )

    poster = data.get("Poster")

    if poster and poster != "N/A":
        await update.message.reply_photo(
            photo=poster,
            caption=f"🎬 {title}"
        )

    await update.message.reply_text(message)


async def series_details(update, item):
    data = api_get(
        f"{TVMAZE_URL}/shows/{item['id']}"
    )

    cast_data = api_get(
        f"{TVMAZE_URL}/shows/{item['id']}/cast"
    )

    episodes = api_get(
        f"{TVMAZE_URL}/shows/{item['id']}/episodes"
    )

    title = data.get("name", "Unknown")

    cast = "\n".join(
        f"- {x['person']['name']} as {x['character']['name']}"
        for x in cast_data[:15]
    ) or "Not available"

    seasons = sorted(set(
        ep.get("season") for ep in episodes
        if ep.get("season") is not None
    ))

    season_info = []
    for season in seasons:
        count = sum(
            1 for ep in episodes if ep.get("season") == season
        )
        season_info.append(f"Season {season}: {count} Episodes")

    episode_info = "\n".join(
        f"S{ep.get('season')} E{ep.get('number')} - "
        f"{ep.get('name')} ({ep.get('airdate') or 'N/A'})"
        for ep in episodes[-15:]
    ) or "Not available"

    network = data.get("network") or {}
    web_channel = data.get("webChannel") or {}
    platform = network.get("name") or web_channel.get("name")

    message = (
        f"WEB SERIES DETAILS\n\n"
        f"Title: {safe(title)}\n"
        f"Premiered: {safe(data.get('premiered'))}\n"
        f"Ended: {safe(data.get('ended'))}\n"
        f"Status: {safe(data.get('status'))}\n"
        f"Language: {safe(data.get('language'))}\n"
        f"Genres: {', '.join(data.get('genres', [])) or 'N/A'}\n"
        f"Rating: {safe((data.get('rating') or {}).get('average'))}\n"
        f"Runtime: {safe(data.get('averageRuntime') or data.get('runtime'))} minutes\n"
        f"Network / Platform: {safe(platform)}\n"
        f"Seasons: {len(seasons)}\n"
        f"Total Episodes: {len(episodes)}\n\n"
        f"SEASON DETAILS:\n"
        f"{chr(10).join(season_info) or 'Not available'}\n\n"
        f"CAST:\n{cast}\n\n"
        f"STORY:\n{clean_html(data.get('summary'))}\n\n"
        f"RECENT EPISODES:\n{episode_info}\n\n"
        f"Official Website: {safe(data.get('officialSite'))}\n"
        f"TVmaze Page: {safe(data.get('url'))}\n\n"
        f"Trailer Search:\n{youtube_link(title)}\n\n"
        f"India OTT Search:\n{justwatch_link(title)}"
    )

    poster = (data.get("image") or {}).get("original") or (
        data.get("image") or {}
    ).get("medium")

    if poster:
        await update.message.reply_photo(
            photo=poster,
            caption=f"📺 {title}"
        )

    await update.message.reply_text(message)


async def handle_message(update, context):
    text = update.message.text.strip()

    results = context.user_data.get("results", [])

    if text.isdigit() and results:
        number = int(text)

        if number < 1 or number > len(results):
            await update.message.reply_text("Invalid number. Try again.")
            return

        item = results[number - 1]
        context.user_data.pop("results", None)

        try:
            if item["type"] == "movie":
                await movie_details(update, item)
            else:
                await series_details(update, item)

        except Exception:
            logging.exception("Details failed")
            await update.message.reply_text(
                "Unable to load details. Please try again."
            )
        return

    await search_all(update, context, text)


async def movie_command(update, context):
    query = " ".join(context.args)
    await search_all(update, context, query, "movie")


async def series_command(update, context):
    query = " ".join(context.args)
    await search_all(update, context, query, "series")


def main():
    if "YOUR_NEW_BOT_TOKEN" in BOT_TOKEN:
        print("Please enter your Telegram Bot Token.")
        return

    if "YOUR_OMDB_API_KEY" in OMDB_API_KEY:
        print("Please enter your OMDb API Key.")
        return

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("help", help_command))
    app.add_handler(CommandHandler("movie", movie_command))
    app.add_handler(CommandHandler("series", series_command))

    app.add_handler(
        MessageHandler(
            filters.TEXT & ~filters.COMMAND,
            handle_message
        )
    )

    print("ZAKRUT MOVIE SERIES BOT STARTED!")
    app.run_polling()


if __name__ == "__main__":
    main()
