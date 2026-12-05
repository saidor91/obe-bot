import discord
from discord.ext import commands
import json
import os
import re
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

threading.Thread(target=run_server, daemon=True).start()

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="!", intents=intents)

# Connessione a MongoDB Atlas
MONGO_URI = os.getenv("MONGO_URI")
client = MongoClient(MONGO_URI)
db = client["globalvision_db"]
votes_collection = db["votes"]
settings_collection = db["settings"]

ESC_POINTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]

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

def format_edition_name(raw_key: str) -> str:
    parts = raw_key.split("_")
    ed_raw = parts[0].lower()
    
    if "duos" in ed_raw:
        formatted = "Globalvision Duos"
    else:
        match = re.search(r'\d+', ed_raw)
        ed_num = match.group() if match else ed_raw.upper()
        formatted = f"Globalvision {ed_num}"
        
    if len(parts) > 1:
        stage_name = parts[1].capitalize()
        formatted += f" ({stage_name})"
        
    return formatted

def parse_song_entry(song_entry: str):
    code = song_entry[:2].upper()
    rest = song_entry[2:].strip()

    rest = re.sub(r'[-–—]?\s*flag_[a-z]{2}\s*[:\-]?\s*', '', rest, flags=re.I)
    rest = rest.lstrip(" -:–—")

    sender = None
    match = re.search(r'\(([^\)]+)\)\s*$', rest)
    if match:
        sender = match.group(1).strip()
        rest = rest[:match.start()].strip()

    return code, rest, sender

def get_senders_list(sender_str: str) -> list:
    if not sender_str:
        return []
    raw_names = re.split(r',|&|\be\b', sender_str, flags=re.I)
    return [name.strip() for name in raw_names if name.strip()]

def should_show_names(user_id: str) -> bool:
    doc = settings_collection.find_one({"user_id": str(user_id)})
    return bool(doc and doc.get("show_names", False))

def format_song_with_flag(song_entry: str, show_names: bool = False, default_sender: str = None) -> str:
    code, song_clean, sender = parse_song_entry(song_entry)
    effective_sender = sender or default_sender
    country_display = get_country_display(code)
    base = f"{country_display} - {song_clean}"
    if show_names and effective_sender:
        base += f" ({effective_sender})"
    return base

def format_nf_song_entry(song_entry: str, show_names: bool = False, nf_sender: str = None) -> str:
    """Formatta una canzone di una NF evitando di mostrare codici numerici come bandiere."""
    code, song_clean, sender = parse_song_entry(song_entry)
    effective_sender = sender or nf_sender
    
    # Se i primi 2 caratteri sono lettere di un paese valido, mostra la bandiera, altrimenti solo il titolo
    if code.isalpha() and code in COUNTRY_NAMES:
        base = f"{get_country_display(code)} - {song_clean}"
    else:
        base = song_clean

    if show_names and effective_sender:
        base += f" ({effective_sender})"
    return base

async def send_chunked_message(ctx, header: str, lines: list):
    current_msg = header
    for line in lines:
        if len(current_msg) + len(line) > 1950:
            await ctx.send(current_msg)
            current_msg = line
        else:
            current_msg += line
    if current_msg.strip():
        await ctx.send(current_msg)

def load_json(filename):
    if os.path.exists(filename):
        with open(filename, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    return {}

@bot.event
async def on_ready():
    print(f"Bot online as {bot.user}!")

@bot.event
async def on_command_error(ctx, error):
    if isinstance(error, commands.CommandNotFound):
        return
    if isinstance(error, commands.CommandInvokeError) and isinstance(error.original, json.JSONDecodeError):
        await ctx.send(f"❌ **Errore di sintassi nel file `data.json`** (riga {error.original.lineno}, colonna {error.original.colno}): controlla virgole e parentesi!")
        return
    await ctx.send(f"⚠️ Errore nel comando: `{error}`")

def get_songs_for_edition_stage(data, edition, stage=None):
    edition = edition.lower()
    if edition not in data or edition == "nf":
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

def get_nf_data(data, edition, nf_key):
    """Recupera (chiave_reale, lista_canzoni, sender_globale) per una NF.
    Supporta sia il formato dict {'sender': '...', 'songs': [...]} sia una semplice lista [...]."""
    nf_root = data.get("nf", {})
    ed_nf = nf_root.get(edition.lower())
    if not isinstance(ed_nf, dict):
        return None, None, None
    for k, v in ed_nf.items():
        if k.lower() == nf_key.lower():
            if isinstance(v, dict):
                return k, v.get("songs", []), v.get("sender")
            elif isinstance(v, list):
                return k, v, None
    return None, None, None

def get_votes_for_key(key):
    doc = votes_collection.find_one({"category": key})
    if doc and "votes" in doc:
        return doc["votes"]
    return {}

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
            (q_lower in m.global_name.lower() if m.global_name else False)):
            return m
            
    return None

# COMANDO PER ATTIVARE I NOMI (!show names)
@bot.command(name="show")
async def show_cmd(ctx, option: str = None):
    if option and option.lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": True}},
            upsert=True
        )
        await ctx.send("👁️ **Submitter names ON:** Ora vedrai `(Nome)` accanto alle canzoni nei comandi.")
    else:
        await ctx.send("ℹ️ Usa `!show names` per attivare i nomi o `!hide names` per disattivarli.")

# COMANDO PER DISATTIVARE I NOMI (!hide names)
@bot.command(name="hide")
async def hide_cmd(ctx, option: str = None):
    if option and option.lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": False}},
            upsert=True
        )
        await ctx.send("🙈 **Submitter names OFF:** I nomi di chi ha inviato le canzoni sono ora nascosti.")
    else:
        await ctx.send("ℹ️ Usa `!hide names` per nascondere i nomi.")

# SUPPORTO PER (!not show names)
@bot.command(name="not")
async def not_cmd(ctx, *args):
    if len(args) >= 2 and args[0].lower() == "show" and args[1].lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": False}},
            upsert=True
        )
        await ctx.send("🙈 **Submitter names OFF:** I nomi di chi ha inviato le canzoni sono ora nascosti.")
    else:
        await ctx.send("❌ Comando non riconosciuto.")

# 1. COMANDO PER VEDERE I CODICI (!codes [edizione] oppure !codes nf [edizione] [paese])
@bot.command(name="codes")
async def codes(ctx, edition: str = None, stage: str = None, nf_country: str = None):
    data = load_json("data.json")
    if not edition:
        cats = ", ".join(k for k in data.keys() if k != "nf")
        await ctx.send(f"📋 **Available editions:** `{cats}`\nUse `!codes edition_name` (es. `!codes gsc4`) o `!codes nf gsc1 IT` per le National Final.")
        return

    edition = edition.lower()
    show_names = should_show_names(str(ctx.author.id))

    if edition == "nf":
        nf_root = data.get("nf", {})
        if not stage:
            nf_eds = ", ".join(nf_root.keys())
            await ctx.send(f"📋 **Editions with National Finals:** `{nf_eds}`\nUse `!codes nf [edition] [country]` (es. `!codes nf gsc1 IT`).")
            return
        ed_nf = nf_root.get(stage.lower())
        if not isinstance(ed_nf, dict):
            await ctx.send(f"❌ Nessuna National Final trovata per `{stage}`.")
            return
        if not nf_country:
            countries = ", ".join(ed_nf.keys())
            await ctx.send(f"📋 **National Finals for {format_edition_name(stage)}:** `{countries}`\nUse `!codes nf {stage} [country]`.")
            return
        real_nf_key, songs, nf_sender = get_nf_data(data, stage, nf_country)
        if not songs:
            await ctx.send(f"❌ National Final `{nf_country}` non trovata in `{stage}`.")
            return

        country_label = COUNTRY_NAMES.get(real_nf_key.upper(), real_nf_key)
        sender_header = f" — by **{nf_sender}**" if (show_names and nf_sender) else ""
        header = f"🎶 **Participants for `{format_edition_name(stage)} - NF {country_label}`{sender_header} ({len(songs)} total):**\n"
        lines = []
        for i, song in enumerate(songs, start=1):
            code, _, _ = parse_song_entry(song)
            formatted_song = format_nf_song_entry(song, show_names, nf_sender)
            lines.append(f"**{i}.** `{code}` {formatted_song}\n")
        await send_chunked_message(ctx, header, lines)
        return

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
            raw_key_name = f"{edition}_{stage}"
        else:
            songs = ed_data
            raw_key_name = edition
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
            raw_key_name = f"{edition} (All Participants)"
        else:
            songs = ed_data
            raw_key_name = edition

    def get_sort_key(song_entry):
        code, _, _ = parse_song_entry(song_entry)
        return COUNTRY_NAMES.get(code, code)

    sorted_songs = sorted(songs, key=get_sort_key)
    formatted_edition_title = format_edition_name(raw_key_name)

    header = f"🎶 **Participants for `{formatted_edition_title}` ({len(sorted_songs)} total - Alphabetical):**\n"
    lines = []
    for i, song in enumerate(sorted_songs, start=1):
        code, _, _ = parse_song_entry(song)
        formatted_song = format_song_with_flag(song, show_names)
        lines.append(f"**{i}.** `{code}` {formatted_song}\n")
    
    await send_chunked_message(ctx, header, lines)

# 2. COMANDO PER INVIARE LA CLASSIFICA (!submit [edizione] ... oppure !submit nf [edizione] [paese] ...)
@bot.command(name="submit")
async def submit(ctx, edition: str, *args):
    data = load_json("data.json")
    edition = edition.lower()
    nf_sender = None
    is_nf = False
    
    if edition == "nf":
        if len(args) < 3:
            await ctx.send("⚠️ Utilizzo per National Final: `!submit nf [edizione] [paese] [codici...]` (es. `!submit nf gsc1 IT 01 02 03`).")
            return
        is_nf = True
        nf_edition = args[0].lower()
        nf_country = args[1]
        codes_list = args[2:]

        real_nf_key, songs, nf_sender = get_nf_data(data, nf_edition, nf_country)
        if not songs:
            await ctx.send(f"❌ National Final `{nf_country}` non trovata per `{nf_edition}`.")
            return

        db_key = f"nf_{nf_edition}_{real_nf_key.lower()}"
        country_label = COUNTRY_NAMES.get(real_nf_key.upper(), real_nf_key)
        title_display = f"{format_edition_name(nf_edition)} - NF {country_label}"
        ed_data = None
        stage = "nf"
    else:
        if edition not in data:
            await ctx.send("❌ Edition not found!")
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
        title_display = format_edition_name(db_key)

    if not songs:
        await ctx.send("❌ Invalid edition or stage configuration.")
        return

    total_songs = len(songs)
    code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)}
    clean_codes = [c.lower() for c in codes_list]
    
    if len(clean_codes) != total_songs:
        await ctx.send(f"⚠️ You must include **all {total_songs} entries**! You entered {len(clean_codes)}.")
        return
        
    if len(set(clean_codes)) != len(clean_codes):
        await ctx.send("⚠️ You cannot vote for the same entry multiple times!")
        return
    
    invalid_codes = [c for c in clean_codes if c not in code_to_index]
    if invalid_codes:
        await ctx.send(f"⚠️ Invalid code(s): `{', '.join(invalid_codes)}`.")
        return

    numbers = [code_to_index[c] + 1 for c in clean_codes]
    user_id = str(ctx.author.id)
    show_names = should_show_names(user_id)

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

    header = f"✅ **Ranking saved for {ctx.author.display_name} in `{title_display}`:**\n"
    lines = []
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            if is_nf:
                formatted_entry = format_nf_song_entry(songs[num - 1], show_names, nf_sender)
            else:
                formatted_entry = format_song_with_flag(songs[num - 1], show_names)
            lines.append(f"**{pos + 1}.** {formatted_entry} — **{points} pts**\n")
    
    await send_chunked_message(ctx, header, lines)

# 3. COMANDO PER LA CLASSIFICA GLOBALE (!global [edizione] oppure !global nf [edizione] [paese])
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, edition: str, stage: str = None, nf_country: str = None):
    data = load_json("data.json")
    edition = edition.lower()
    is_nf = False
    nf_sender = None
    
    if edition == "nf":
        if not stage or not nf_country:
            await ctx.send("⚠️ Utilizzo per National Final: `!global nf [edizione] [paese]` (es. `!global nf gsc1 IT`).")
            return
        is_nf = True
        nf_edition = stage.lower()
        real_nf_key, songs, nf_sender = get_nf_data(data, nf_edition, nf_country)
        if not songs:
            await ctx.send(f"❌ National Final `{nf_country}` non trovata per `{nf_edition}`.")
            return
        db_key = f"nf_{nf_edition}_{real_nf_key.lower()}"
        country_label = COUNTRY_NAMES.get(real_nf_key.upper(), real_nf_key)
        title_display = f"{format_edition_name(nf_edition)} - NF {country_label}"
    else:
        if stage:
            stage = stage.lower()
            db_key = f"{edition}_{stage}"
            songs = get_songs_for_edition_stage(data, edition, stage)
        else:
            db_key = edition
            songs = get_songs_for_edition_stage(data, edition, None)
        title_display = format_edition_name(db_key)

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    category_votes = get_votes_for_key(db_key)
    if not category_votes:
        await ctx.send(f"📭 No one has voted for `{title_display}` yet.")
        return

    scores = {song: 0 for song in songs}
    for user_votes in category_votes.values():
        for pos, num in enumerate(user_votes):
            if pos < len(ESC_POINTS) and num <= len(songs):
                voted_song = songs[num - 1]
                scores[voted_song] += ESC_POINTS[pos]

    sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
    show_names = should_show_names(str(ctx.author.id))

    header = f"🏆 **Global Leaderboard - `{title_display}`** ({len(category_votes)} voters):\n"
    lines = []
    for pos, (song, points) in enumerate(sorted_ranking, start=1):
        if is_nf:
            formatted_entry = format_nf_song_entry(song, show_names, nf_sender)
        else:
            formatted_entry = format_song_with_flag(song, show_names)
        lines.append(f"**{pos}.** {formatted_entry} — **{points} pts**\n")

    await send_chunked_message(ctx, header, lines)

# 3b. COMANDO BIAS PERSONALE (!bias oppure !bias user)
@bot.command(name="bias")
async def bias_cmd(ctx, *, args: str = None):
    mode = "country"
    user_query = None

    if args:
        parts = args.strip().split(None, 1)
        if parts[0].lower() == "user":
            mode = "user"
            if len(parts) > 1:
                user_query = parts[1]
        else:
            user_query = args.strip()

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
    percentages_map = {}

    for edition, ed_data in data.items():
        if edition == "nf":
            continue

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
                    code, _, sender_str = parse_song_entry(song_entry)
                    pct = 100.0 * (total_songs - 1 - rank_idx) / (total_songs - 1)

                    if mode == "country":
                        key = code
                        if key not in percentages_map:
                            percentages_map[key] = []
                        percentages_map[key].append(pct)
                    else:
                        senders = get_senders_list(sender_str)
                        for sender in senders:
                            key = sender
                            if key not in percentages_map:
                                percentages_map[key] = []
                            percentages_map[key].append(pct)

    if not percentages_map:
        if mode == "user":
            await ctx.send(f"📭 No submitter data found for {target_user.display_name}'s rankings (make sure songs in `data.json` have `(Username)`).")
        else:
            await ctx.send(f"📭 {target_user.display_name} hasn't submitted any rankings yet!")
        return

    bias_averages = {}
    for key, pcts in percentages_map.items():
        bias_averages[key] = (sum(pcts) / len(pcts), len(pcts))

    sorted_bias = sorted(bias_averages.items(), key=lambda x: x[1][0], reverse=True)

    title_type = "User Bias Ranking" if mode == "user" else "Country Bias Ranking"
    header = f"📊 **{title_type} for {target_user.display_name}** (Average % across editions):\n"
    lines = []

    for pos, (key, (avg_pct, count)) in enumerate(sorted_bias, start=1):
        ed_label = "edition" if count == 1 else "editions"
        display_label = get_country_display(key) if mode == "country" else f"👤 **{key}**"
        lines.append(f"**{pos}.** {display_label} — **{avg_pct:.1f}%** *({count} {ed_label})*\n")

    await send_chunked_message(ctx, header, lines)

# 3c. COMANDO CLOG (!clog [nazione] [@utente] oppure !clog user [nome] [@utente])
@bot.command(name="clog")
async def clog_cmd(ctx, *, args: str = None):
    if not args:
        await ctx.send("ℹ️ Utilizzo: `!clog [nazione] [@utente]` oppure `!clog user [nome] [@utente]`.")
        return

    args_clean = " ".join(args.strip().split())
    parts = args_clean.split(" ")
    
    mode = "country"
    query = ""
    target_user = ctx.author

    if parts[0].lower() == "user":
        mode = "user"
        remaining_parts = parts[1:]
        if not remaining_parts:
            await ctx.send("⚠️ Specifica il nome di un mittente (es. `!clog user Mario`).")
            return
        
        if len(remaining_parts) >= 2:
            last_arg = remaining_parts[-1]
            possible_user = find_member(ctx, last_arg)
            if possible_user:
                target_user = possible_user
                query = " ".join(remaining_parts[:-1])
            else:
                query = " ".join(remaining_parts)
        else:
            query = remaining_parts[0]
    else:
        if len(parts) >= 2:
            last_arg = parts[-1]
            possible_user = find_member(ctx, last_arg)
            if possible_user:
                target_user = possible_user
                query = " ".join(parts[:-1])
            else:
                query = " ".join(parts)
        else:
            query = parts[0]

    if not query:
        await ctx.send("⚠️ Specifica una nazione o un mittente valido.")
        return

    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    user_id = str(target_user.id)
    results = []

    target_code = None
    if mode == "country":
        q_upper = query.upper()
        if len(q_upper) == 2 and q_upper in COUNTRY_NAMES:
            target_code = q_upper
        else:
            for code, name in COUNTRY_NAMES.items():
                if name.lower() == query.lower():
                    target_code = code
                    break
            if not target_code:
                target_code = q_upper[:2]

    for edition, ed_data in data.items():
        if edition == "nf":
            continue

        db_key = edition
        songs = get_songs_for_edition_stage(data, edition, None)

        if not songs:
            continue

        category_votes = get_votes_for_key(db_key)
        user_has_voted = (category_votes and user_id in category_votes)
        user_numbers = category_votes.get(user_id, []) if user_has_voted else []

        for global_idx, song_entry in enumerate(songs):
            code, song_clean, sender_str = parse_song_entry(song_entry)

            matched = False
            if mode == "country":
                if code == target_code:
                    matched = True
            else:
                senders = get_senders_list(sender_str)
                if any(s.lower() == query.lower() for s in senders):
                    matched = True

            if matched:
                formatted_edition_title = format_edition_name(edition)
                show_names_val = should_show_names(str(ctx.author.id))
                formatted_song = format_song_with_flag(song_entry, show_names_val)

                if user_has_voted:
                    try:
                        user_rank = user_numbers.index(global_idx + 1) + 1
                        results.append((formatted_edition_title, formatted_song, f"**{user_rank}° / {len(songs)}**", False))
                    except ValueError:
                        results.append((formatted_edition_title, formatted_song, "❌ **Not ranked**", True))
                else:
                    results.append((formatted_edition_title, formatted_song, "❌ **Not ranked**", True))

    if not results:
        if mode == "country":
            await ctx.send(f"📭 Nessun risultato trovato per la nazione `{query}` in nessuna edizione.")
        else:
            await ctx.send(f"📭 Nessun risultato trovato per il mittente `{query}` in nessuna edizione.")
        return

    header_label = f"Country Log (Total): {query.upper()}" if mode == "country" else f"User Log (Total): {query}"
    header = f"📜 **{header_label} (per {target_user.display_name}):**\n"
    lines = []

    for ed_title, song_str, status_str, is_not_ranked in results:
        if is_not_ranked:
            lines.append(f"• **{ed_title}**: ~~{song_str}~~ — {status_str}\n")
        else:
            lines.append(f"• **{ed_title}**: {song_str} — {status_str}\n")

    await send_chunked_message(ctx, header, lines)

# 4. COMANDO LISTA VINCITORI GLOBALI (!winners) E NATIONAL FINALS (!winners gscxx)
@bot.command(name="winners")
async def winners(ctx, edition: str = None):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    show_names = should_show_names(str(ctx.author.id))

    if edition:
        ed_key = edition.lower()
        nf_root = data.get("nf", {})
        ed_nfs = nf_root.get(ed_key)

        if not isinstance(ed_nfs, dict) or not ed_nfs:
            await ctx.send(f"📭 Nessuna National Final trovata per **{format_edition_name(ed_key)}**.")
            return

        formatted_ed = format_edition_name(ed_key)
        header = f"👑 **National Final Winners - {formatted_ed}:**\n"
        lines = []

        for nf_country in ed_nfs.keys():
            real_nf_key, songs, nf_sender = get_nf_data(data, ed_key, nf_country)
            db_key = f"nf_{ed_key}_{real_nf_key.lower()}"
            category_votes = get_votes_for_key(db_key)
            flag = get_flag_emoji(real_nf_key)
            country_name = COUNTRY_NAMES.get(real_nf_key.upper(), real_nf_key)

            if category_votes and songs:
                scores = {song: 0 for song in songs}
                for user_votes in category_votes.values():
                    for pos, num in enumerate(user_votes):
                        if pos < len(ESC_POINTS) and num <= len(songs):
                            scores[songs[num - 1]] += ESC_POINTS[pos]

                sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
                if sorted_ranking:
                    winner_song, winner_pts = sorted_ranking[0]
                    _, song_clean, song_sender = parse_song_entry(winner_song)
                    effective_sender = song_sender or nf_sender
                    song_display = f"{song_clean} ({effective_sender})" if (show_names and effective_sender) else song_clean
                    lines.append(f"• {flag} **{country_name}**: {song_display} (**{winner_pts} pts**)\n")
            else:
                sender_note = f" ({nf_sender})" if (show_names and nf_sender) else ""
                lines.append(f"• {flag} **{country_name}**{sender_note}: *Nessun voto registrato*\n")

        await send_chunked_message(ctx, header, lines)
        return

    header = "👑 **Globalvision Winners:**\n"
    lines = []

    for ed_name, ed_data in data.items():
        if ed_name == "nf":
            continue

        if isinstance(ed_data, dict):
            category_votes = get_votes_for_key(ed_name)
            songs = get_songs_for_edition_stage(data, ed_name, None)
            
            if not category_votes and "final" in ed_data:
                category_votes = get_votes_for_key(f"{ed_name}_final")
                songs = get_songs_for_edition_stage(data, ed_name, "final")
        else:
            songs = ed_data
            category_votes = get_votes_for_key(ed_name)

        if category_votes and songs:
            scores = {song: 0 for song in songs}
            for user_votes in category_votes.values():
                for pos, num in enumerate(user_votes):
                    if pos < len(ESC_POINTS) and num <= len(songs):
                        scores[songs[num - 1]] += ESC_POINTS[pos]
            
            sorted_ranking = sorted(scores.items(), key=lambda x: x[1], reverse=True)
            if sorted_ranking:
                winner_song, winner_pts = sorted_ranking[0]
                formatted_winner = format_song_with_flag(winner_song, show_names)
                formatted_edition_title = format_edition_name(ed_name)
                lines.append(f"• **{formatted_edition_title}**: {formatted_winner} (**{winner_pts} pts**)\n")

    if not lines:
        await ctx.send("📭 No votes have been cast in any edition yet.")
        return

    await send_chunked_message(ctx, header, lines)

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

    show_names = should_show_names(str(ctx.author.id))
    user_id = str(target_user.id)
    header = f"👑 **Personal Winners for {target_user.display_name}:**\n"
    lines = []

    for edition, ed_data in data.items():
        if edition == "nf":
            continue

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
                    formatted_favorite = format_song_with_flag(songs[top_song_num - 1], show_names)
                    formatted_edition_title = format_edition_name(edition)
                    lines.append(f"• **{formatted_edition_title}**: {formatted_favorite} (**12 pts**)\n")

    if not lines:
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted any rankings yet!")
        return

    await send_chunked_message(ctx, header, lines)

# 6. COMANDO CLASSIFICA PERSONALE (!view gsc1 [utente] oppure !view nf gsc1 IT [utente])
@bot.command(name="view")
async def view_edition(ctx, edition: str, *args):
    data = load_json("data.json")
    edition = edition.lower()
    is_nf = False
    nf_sender = None

    if edition == "nf":
        if len(args) < 2:
            await ctx.send("⚠️ Utilizzo per National Final: `!view nf [edizione] [paese] [utente]` (es. `!view nf gsc1 IT`).")
            return
        is_nf = True
        nf_edition = args[0].lower()
        nf_country = args[1]
        user_query = " ".join(args[2:]) if len(args) > 2 else None

        real_nf_key, songs, nf_sender = get_nf_data(data, nf_edition, nf_country)
        if not songs:
            await ctx.send(f"❌ National Final `{nf_country}` non trovata per `{nf_edition}`.")
            return

        db_key = f"nf_{nf_edition}_{real_nf_key.lower()}"
        country_label = COUNTRY_NAMES.get(real_nf_key.upper(), real_nf_key)
        title_display = f"{format_edition_name(nf_edition)} - NF {country_label}"
    else:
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

        if stage:
            db_key = f"{edition}_{stage}"
            songs = get_songs_for_edition_stage(data, edition, stage)
        else:
            db_key = edition
            songs = get_songs_for_edition_stage(data, edition, None)
        title_display = format_edition_name(db_key)

    if user_query:
        target_user = find_member(ctx, user_query)
        if not target_user:
            await ctx.send(f"❌ User `{user_query}` not found in this server!")
            return
    else:
        target_user = ctx.author

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    category_votes = get_votes_for_key(db_key)
    user_id = str(target_user.id)

    if not category_votes or user_id not in category_votes:
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted a ranking for `{title_display}` yet!")
        return

    show_names = should_show_names(str(ctx.author.id))
    user_numbers = category_votes[user_id]
    header = f"📋 **{target_user.display_name}'s ranking for `{title_display}`:**\n"
    lines = []
    for pos, num in enumerate(user_numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            if is_nf:
                formatted_entry = format_nf_song_entry(songs[num - 1], show_names, nf_sender)
            else:
                formatted_entry = format_song_with_flag(songs[num - 1], show_names)
            lines.append(f"**{pos + 1}.** {formatted_entry} — **{points} pts**\n")

    await send_chunked_message(ctx, header, lines)

# Avvio del bot
bot.run(os.getenv("DISCORD_TOKEN"))
