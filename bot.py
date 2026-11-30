import discord
from discord.ext import commands
import json
import os
import threading
from http.server import HTTPServer, BaseHTTPRequestHandler
from pymongo import MongoClient

# Mini server web per soddisfare i requisiti di Render (mantiene il bot attivo)
class HealthCheckHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is alive!")

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

def run_server():
    port = int(os.environ.get("PORT", 10000))
    server = HTTPServer(("0.0.0.0", port), HealthCheckHandler)
    server.serve_forever()

# Avvia il server in background
threading.Thread(target=run_server, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True  # Necessario per cercare gli utenti tramite username o nickname

bot = commands.Bot(command_prefix="!", intents=intents)

# Connessione a MongoDB Atlas tramite variabile d'ambiente
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client["globalvision_db"]
votes_collection = db["votes"]

# Punti Globalvision standard per la top 10
ESC_POINTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]

# Dizionario codici ISO -> Nome completo della nazione
COUNTRY_NAMES = {
    "AD": "Andorra", "AE": "United Arab Emirates", "AF": "Afghanistan", "AG": "Antigua and Barbuda",
    "AL": "Albania", "AM": "Armenia", "AO": "Angola", "AR": "Argentina", "AT": "Austria",
    "AU": "Australia", "AZ": "Azerbaijan", "BA": "Bosnia and Herzegovina", "BB": "Barbados",
    "BD": "Bangladesh", "BE": "Belgium", "BF": "Burkina Faso", "BG": "Bulgaria", "BH": "Bahrain",
    "BI": "Burundi", "BJ": "Benin", "BN": "Brunei", "BO": "Bolivia", "BR": "Brazil",
    "BS": "Bahamas", "BT": "Bhutan", "BW": "Botswana", "BY": "Belarus", "BZ": "Belize",
    "CA": "Canada", "CD": "DR Congo", "CF": "Central African Republic", "CG": "Republic of the Congo",
    "CH": "Switzerland", "CI": "Ivory Coast", "CL": "Chile", "CM": "Cameroon", "CN": "China",
    "CO": "Colombia", "CR": "Costa Rica", "CU": "Cuba", "CV": "Cape Verde", "CY": "Cyprus",
    "CZ": "Czechia", "DE": "Germany", "DJ": "Djibouti", "DK": "Denmark", "DM": "Dominica",
    "DO": "Dominican Republic", "DZ": "Algeria", "EC": "Ecuador", "EE": "Estonia", "EG": "Egypt",
    "ER": "Eritrea", "ES": "Spain", "ET": "Ethiopia", "FI": "Finland", "FJ": "Fiji",
    "FM": "Micronesia", "FR": "France", "GA": "Gabon", "GB": "United Kingdom", "GD": "Grenada",
    "GE": "Georgia", "GH": "Ghana", "GM": "Gambia", "GN": "Guinea", "GQ": "Equatorial Guinea",
    "GR": "Greece", "GT": "Guatemala", "GW": "Guinea-Bissau", "GY": "Guyana", "HK": "Hong Kong",
    "HN": "Honduras", "HR": "Croatia", "HT": "Haiti", "HU": "Hungary", "ID": "Indonesia",
    "IE": "Ireland", "IL": "Israel", "IN": "India", "IQ": "Iraq", "IR": "Iran",
    "IS": "Iceland", "IT": "Italy", "JM": "Jamaica", "JO": "Jordan", "JP": "Japan",
    "KE": "Kenya", "KG": "Kyrgyzstan", "KH": "Cambodia", "KI": "Kiribati", "KM": "Comoros",
    "KN": "Saint Kitts and Nevis", "KP": "North Korea", "KR": "South Korea", "KW": "Kuwait",
    "KZ": "Kazakhstan", "LA": "Laos", "LB": "Lebanon", "LC": "Saint Lucia", "LI": "Liechtenstein",
    "LK": "Sri Lanka", "LR": "Liberia", "LS": "Lesotho", "LT": "Lithuania", "LU": "Luxembourg",
    "LV": "Latvia", "LY": "Libya", "MA": "Morocco", "MC": "Monaco", "MD": "Moldova",
    "ME": "Montenegro", "MG": "Madagascar", "MH": "Marshall Islands", "MK": "North Macedonia",
    "ML": "Mali", "MM": "Myanmar", "MN": "Mongolia", "MO": "Macau", "MR": "Mauritania",
    "MT": "Malta", "MU": "Mauritius", "MV": "Maldives", "MW": "Malawi", "MX": "Mexico",
    "MY": "Malaysia", "MZ": "Mozambique", "NA": "Namibia", "NE": "Niger", "NG": "Nigeria",
    "NI": "Nicaragua", "NL": "Netherlands", "NO": "Norway", "NP": "Nepal", "NR": "Nauru",
    "NZ": "New Zealand", "OM": "Oman", "PA": "Panama", "PE": "Peru", "PG": "Papua New Guinea",
    "PH": "Philippines", "PK": "Pakistan", "PL": "Poland", "PR": "Puerto Rico", "PS": "Palestine",
    "PT": "Portugal", "PW": "Palau", "PY": "Paraguay", "QA": "Qatar", "RO": "Romania",
    "RS": "Serbia", "RU": "Russia", "RW": "Rwanda", "SA": "Saudi Arabia", "SB": "Solomon Islands",
    "SC": "Seychelles", "SD": "Sudan", "SE": "Sweden", "SG": "Singapore", "SI": "Slovenia",
    "SK": "Slovakia", "SL": "Sierra Leone", "SM": "San Marino", "SN": "Senegal", "SO": "Somalia",
    "SR": "Suriname", "SS": "South Sudan", "ST": "Sao Tome and Principe", "SV": "El Salvador",
    "SY": "Syria", "SZ": "Eswatini", "TD": "Chad", "TG": "Togo", "TH": "Thailand",
    "TJ": "Tajikistan", "TL": "Timor-Leste", "TM": "Turkmenistan", "TN": "Tunisia", "TO": "Tonga",
    "TR": "Turkey", "TT": "Trinidad and Tobago", "TV": "Tuvalu", "TW": "Taiwan", "TZ": "Tanzania",
    "UA": "Ukraine", "UG": "Uganda", "UK": "United Kingdom", "US": "United States", "UY": "Uruguay",
    "UZ": "Uzbekistan", "VA": "Vatican City", "VC": "Saint Vincent and the Grenadines",
    "VE": "Venezuela", "VN": "Vietnam", "VU": "Vanuatu", "WS": "Samoa", "XK": "Kosovo",
    "YE": "Yemen", "ZA": "South Africa", "ZM": "Zambia", "ZW": "Zimbabwe"
}

def get_flag_emoji(code: str) -> str:
    code = code.upper()
    flag_code = "GB" if code == "UK" else code
    if len(flag_code) == 2 and flag_code.isalpha():
        return "".join(chr(ord(c) + 0x1F1A5) for c in flag_code)
    return "🏳️"

def get_country_display(code: str) -> str:
    code = code.upper()
    flag = get_flag_emoji(code)
    name = COUNTRY_NAMES.get(code, code)
    return f"{flag} **{name}**"

def format_song_with_flag(song_entry: str) -> str:
    """Rimuove completamente qualsiasi residuo di flag_xx e restituisce '[Bandiera] Nome Paese - Artista - Canzone'."""
    code = song_entry[:2].upper()
    country_display = get_country_display(code)
    rest = song_entry[2:].strip()

    # Rimuove prefissi come '- flag_xx:' oppure 'flag_xx:'
    import re
    rest = re.sub(r'[-–—]?\s*flag_[a-z]{2}\s*[:\-]?\s*', '', rest, flags=re.IGNORECASE)
    rest = rest.lstrip(" -:–—")
    
    return f"{country_display} - {rest}"

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}

@bot.event
async def on_ready():
    print(f"Bot online as {bot.user}!")

# Funzione per estrarre la lista delle canzoni gestendo sia le liste semplici che le serate
def get_songs_for_edition_stage(data, edition, stage=None):
    edition = edition.lower()
    if edition not in data:
        return None
    
    ed_data = data[edition]
    if isinstance(ed_data, dict):
        if stage:
            stage = stage.lower()
            return ed_data.get(stage)
        else:
            unique_songs = []
            seen = set()
            for s_list in ed_data.values():
                for song in s_list:
                    if song not in seen:
                        seen.add(song)
                        unique_songs.append(song)
            return unique_songs
    elif isinstance(ed_data, list):
        return ed_data
    return None

def get_votes_for_key(key):
    doc = votes_collection.find_one({"category": key})
    if doc and "votes" in doc:
        return doc["votes"]
    return {}

# Helper per cercare un membro del server da menzione, ID, username o display_name
def find_member(ctx, query: str):
    if not ctx.guild or not query:
        return None
    
    clean_query = query.strip("<@!>")
    
    if clean_query.isdigit():
        member = ctx.guild.get_member(int(clean_query))
        if member:
            return member
            
    q_lower = query.lower()
    for m in ctx.guild.members:
        if (m.name.lower() == q_lower or 
            m.display_name.lower() == q_lower or 
            (m.global_name and m.global_name.lower() == q_lower)):
            return m
            
    for m in ctx.guild.members:
        if (q_lower in m.name.lower() or 
            q_lower in m.display_name.lower() or 
            (m.global_name and q_lower in m.global_name.lower())):
            return m
            
    return None

# 1. COMANDO PER VEDERE I CODICI (!codes)
@bot.command(name="codes")
async def codes(ctx, edition: str = None, stage: str = None):
    data = load_json("data.json")
    if not edition:
        cats = ", ".join(data.keys())
        await ctx.send(f"📋 **Available editions:** `{cats}`\nUse `!codes edition_name` (es. `!codes gsc4`) o specifica la serata (es. `!codes gsc4 sf1`).")
        return

    edition = edition.lower()
    if edition not in data:
        await ctx.send("❌ Edition not found!")
        return

    ed_data = data[edition]
    
    if stage:
        stage = stage.lower()
        if isinstance(ed_data, dict):
            if stage not in ed_data:
                stages = ", ".join(ed_data.keys())
                await ctx.send(f"❌ Stage not found! Available stages for `{edition}`: `{stages}`.")
                return
            songs = ed_data[stage]
            key_name = f"{edition}_{stage}"
        else:
            songs = ed_data
            key_name = edition
    else:
        if isinstance(ed_data, dict):
            unique_songs = []
            seen = set()
            for s_list in ed_data.values():
                for song in s_list:
                    if song not in seen:
                        seen.add(song)
                        unique_songs.append(song)
            songs = unique_songs
            key_name = f"{edition} (All Participants)"
        else:
            songs = ed_data
            key_name = edition

    text = f"🎶 **Participants for `{key_name}` ({len(songs)} total):**\n"
    for i, song in enumerate(songs, start=1):
        formatted_song = format_song_with_flag(song)
        text += f"**{i}.** {formatted_song}\n"
        if len(text) > 1900:
            text += "\n*(...and many more!)*"
            break
    
    await ctx.send(text)

# 2. COMANDO PER INVIARE LA CLASSIFICA (!submit)
@bot.command(name="submit")
async def submit(ctx, edition: str, *args):
    data = load_json("data.json")
    edition = edition.lower()
    
    if edition not in data:
        await ctx.send(f"❌ Edition not found!")
        return

    ed_data = data[edition]
    possible_stages = list(ed_data.keys()) if isinstance(ed_data, dict) else []
    
    if args and possible_stages and args[0].lower() in possible_stages:
        stage = args[0].lower()
        codes_list = args[1:]
        db_key = f"{edition}_{stage}"
        songs = get_songs_for_edition_stage(data, edition, stage)
    else:
        stage = None
        codes_list = args
        db_key = edition
        songs = get_songs_for_edition_stage(data, edition, None)

    if not songs:
        await ctx.send(f"❌ Invalid edition or stage configuration.")
        return

    total_songs = len(songs)
    code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)}
    clean_codes = [c.lower() for c in codes_list]
    
    if len(clean_codes) != total_songs:
        await ctx.send(f"⚠️ You must include **all {total_songs} countries**! You entered {len(clean_codes)}.")
        return
        
    if len(set(clean_codes)) != len(clean_codes):
        await ctx.send("⚠️ You cannot vote for the same country multiple times!")
        return
    
    invalid_codes = [c for c in clean_codes if c not in code_to_index]
    if invalid_codes:
        await ctx.send(f"⚠️ Invalid code(s): `{', '.join(invalid_codes)}`.")
        return

    numbers = [code_to_index[c] + 1 for c in clean_codes]
    user_id = str(ctx.author.id)

    votes_collection.update_one(
        {"category": db_key},
        {"$set": {f"votes.{user_id}": numbers}},
        upsert=True
    )

    if isinstance(ed_data, dict) and stage is None:
        for s_name, s_songs in ed_data.items():
            sub_key = f"{edition}_{s_name}"
            sub_code_to_index = {song[:2].lower(): idx for idx, song in enumerate(s_songs)}
            sub_numbers = []
            for num in numbers:
                global_song = songs[num - 1]
                if global_song in s_songs:
                    sub_numbers.append(sub_code_to_index[global_song[:2].lower()] + 1)
            
            if sub_numbers:
                votes_collection.update_one(
                    {"category": sub_key},
                    {"$set": {f"votes.{user_id}": sub_numbers}},
                    upsert=True
                )

    summary = f"✅ **Ranking saved for {ctx.author.display_name} in `{db_key}`:**\n"
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            formatted_entry = format_song_with_flag(songs[num - 1])
            summary += f"**{pos + 1}.** {formatted_entry} — **{points} pts**\n"
        if len(summary) > 1900:
            summary += "\n*(...truncated)*"
            break
    
    await ctx.send(summary)

# 3. COMANDO PER LA CLASSIFICA GLOBALE (!global)
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, edition: str, stage: str = None):
    data = load_json("data.json")
    edition = edition.lower()
    
    if stage:
        stage = stage.lower()
        db_key = f"{edition}_{stage}"
        songs = get_songs_for_edition_stage(data, edition, stage)
    else:
        db_key = edition
        songs = get_songs_for_edition_stage(data, edition, None)

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    category_votes = get_votes_for_key(db_key)
    if not category_votes:
        await ctx.send(f"📭 No one has voted for `{db_key}` yet.")
        return

    scores = {song: 0 for song in songs}
    for user_votes in category_votes.values():
        for pos, num in enumerate(user_votes):
            if pos < len(ESC_POINTS) and num <= len(songs):
                voted_song = songs[num - 1]
                scores[voted_song] += ESC_POINTS[pos]

    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    result = f"🏆 **Global Leaderboard - `{db_key}`** ({len(category_votes)} voters):\n"
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        formatted_entry = format_song_with_flag(song)
        result += f"**{pos}.** {formatted_entry} — **{points} pts**\n"
        if len(result) > 1900:
            result += "\n*(...truncated)*"
            break

    await ctx.send(result)

# 3b. COMANDO BIAS PERSONALE DELLE NAZIONI (!bias oppure !bias username)
@bot.command(name="bias")
async def bias_cmd(ctx, *, user_query: str = None):
    if user_query:
        target_user = find_member(ctx, user_query)
        if not target_user:
            await ctx.send(f"❌ User `{user_query}` not found in this server!")
            return
    else:
        target_user = ctx.author

    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    user_id = str(target_user.id)
    country_percentages = {}

    for edition, ed_data in data.items():
        if isinstance(ed_data, dict):
            db_key = edition
            songs = get_songs_for_edition_stage(data, edition, None)
            category_votes = get_votes_for_key(db_key)

            if (not category_votes or user_id not in category_votes) and "final" in ed_data:
                db_key = f"{edition}_final"
                songs = get_songs_for_edition_stage(data, edition, "final")
                category_votes = get_votes_for_key(db_key)
        else:
            db_key = edition
            songs = ed_data
            category_votes = get_votes_for_key(db_key)

        if category_votes and user_id in category_votes and songs:
            user_numbers = category_votes[user_id]
            total_songs = len(songs)
            if total_songs <= 1:
                continue

            for rank_idx, num in enumerate(user_numbers):
                if num <= len(songs):
                    song_entry = songs[num - 1]
                    country_code = song_entry[:2].upper()
                    pct = 100.0 * (total_songs - 1 - rank_idx) / (total_songs - 1)
                    
                    if country_code not in country_percentages:
                        country_percentages[country_code] = []
                    country_percentages[country_code].append(pct)

    if not country_percentages:
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted any rankings yet!")
        return

    country_bias = {}
    for code, pcts in country_percentages.items():
        country_bias[code] = (sum(pcts) / len(pcts), len(pcts))

    sorted_bias = sorted(country_bias.items(), key=lambda x: x[1][0], reverse=True)

    result = f"📊 **Country Bias Ranking for {target_user.display_name}** (Average % across editions):\n"
    for pos, (code, (avg_pct, count)) in enumerate(sorted_bias, start=1):
        ed_label = "edition" if count == 1 else "editions"
        country_label = get_country_display(code)
        result += f"**{pos}.** {country_label} — **{avg_pct:.1f}%** *({count} {ed_label})*\n"
        if len(result) > 1900:
            result += "\n*(...truncated)*"
            break

    await ctx.send(result)

# 4. COMANDO LISTA VINCITORI GLOBALI (!winners)
@bot.command(name="winners")
async def winners(ctx):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    text = "👑 **Globalvision Winners:**\n"
    found_winner = False

    for edition, ed_data in data.items():
        if isinstance(ed_data, dict):
            category_votes = get_votes_for_key(edition)
            songs = get_songs_for_edition_stage(data, edition, None)
            
            if not category_votes and "final" in ed_data:
                category_votes = get_votes_for_key(f"{edition}_final")
                songs = get_songs_for_edition_stage(data, edition, "final")
        else:
            songs = ed_data
            category_votes = get_votes_for_key(edition)

        if category_votes and songs:
            scores = {song: 0 for song in songs}
            for user_votes in category_votes.values():
                for pos, num in enumerate(user_votes):
                    if pos < len(ESC_POINTS) and num <= len(songs):
                        scores[songs[num - 1]] += ESC_POINTS[pos]
            
            sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            if sorted_ranking:
                winner_song, winner_pts = sorted_ranking[0]
                formatted_winner = format_song_with_flag(winner_song)
                text += f"• **{edition.upper()}**: {formatted_winner} (**{winner_pts} pts**)\n"
                found_winner = True

    if not found_winner:
        text = "📭 No votes have been cast in any edition yet."

    await ctx.send(text)

# 5. COMANDO VINCITORI PERSONALI (!pwinners oppure !pwinners username)
@bot.command(name="pwinners")
async def pwinners(ctx, *, user_query: str = None):
    if user_query:
        target_user = find_member(ctx, user_query)
        if not target_user:
            await ctx.send(f"❌ User `{user_query}` not found in this server!")
            return
    else:
        target_user = ctx.author

    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    user_id = str(target_user.id)
    text = f"👑 **Personal Winners for {target_user.display_name}:**\n"
    found_any = False

    for edition, ed_data in data.items():
        if isinstance(ed_data, dict):
            db_key = edition
            songs = get_songs_for_edition_stage(data, edition, None)
            category_votes = get_votes_for_key(db_key)
            
            if not category_votes and "final" in ed_data:
                db_key = f"{edition}_final"
                songs = get_songs_for_edition_stage(data, edition, "final")
                category_votes = get_votes_for_key(db_key)
        else:
            db_key = edition
            songs = ed_data
            category_votes = get_votes_for_key(db_key)

        if category_votes and user_id in category_votes and songs:
            user_numbers = category_votes[user_id]
            if user_numbers:
                top_song_num = user_numbers[0]
                if top_song_num <= len(songs):
                    formatted_favorite = format_song_with_flag(songs[top_song_num - 1])
                    text += f"• **{edition.upper()}**: {formatted_favorite} (**12 pts**)\n"
                    found_any = True

    if not found_any:
        text = f"📭 {target_user.display_name} hasn't submitted any rankings yet!"

    await ctx.send(text)

# 6. COMANDO CLASSIFICA PERSONALE (!view gsc1 [utente] oppure !view gsc4 sf1 [utente])
@bot.command(name="view")
async def view_edition(ctx, edition: str, *args):
    data = load_json("data.json")
    edition = edition.lower()

    if edition not in data:
        await ctx.send("❌ Edition not found!")
        return

    ed_data = data[edition]
    possible_stages = list(ed_data.keys()) if isinstance(ed_data, dict) else []

    stage = None
    user_query = None

    if args:
        if possible_stages and args[0].lower() in possible_stages:
            stage = args[0].lower()
            if len(args) > 1:
                user_query = " ".join(args[1:])
        else:
            user_query = " ".join(args)

    if user_query:
        target_user = find_member(ctx, user_query)
        if not target_user:
            await ctx.send(f"❌ User `{user_query}` not found in this server!")
            return
    else:
        target_user = ctx.author

    if stage:
        db_key = f"{edition}_{stage}"
        songs = get_songs_for_edition_stage(data, edition, stage)
    else:
        db_key = edition
        songs = get_songs_for_edition_stage(data, edition, None)

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    category_votes = get_votes_for_key(db_key)
    user_id = str(target_user.id)

    if not category_votes or user_id not in category_votes:
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted a ranking for `{db_key}` yet!")
        return

    user_numbers = category_votes[user_id]
    summary = f"📋 **{target_user.display_name}'s ranking for `{db_key}`:**\n"
    for pos, num in enumerate(user_numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            formatted_entry = format_song_with_flag(songs[num - 1])
            summary += f"**{pos + 1}.** {formatted_entry} — **{points} pts**\n"
        if len(summary) > 1900:
            summary += "\n*(...truncated)*"
            break

    await ctx.send(summary)

# Avvio del bot
bot.run(os.getenv("DISCORD_TOKEN"))
