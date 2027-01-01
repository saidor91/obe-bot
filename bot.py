import discord
from discord.ext import commands
import json
import math
import os
import re
import statistics
import unicodedata
import threading
from datetime import datetime, timezone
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
links_collection = db["entry_links"]

ESC_POINTS = [12, 10, 8, 7, 6, 5, 4, 3, 2, 1]
EMBED_ACCENT_COLOR = 0xFF2A85
ENTRY_ACCENT_COLOR = 0x1DB954
CLOG_ACCENT_COLOR = 0x1DB954
VALID_MODES = {"m-1", "m-2", "m-3", "m-4"}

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


def get_flag_thumbnail_url(code: str) -> str | None:
    code = code.upper()
    iso = "gb" if code == "UK" else code.lower()
    if len(iso) == 2 and iso.isalpha() and iso != "xk":
        return f"https://flagcdn.com/w160/{iso}.png"
    return None


def get_ordinal(n: int) -> str:
    if 11 <= (n % 100) <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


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
    elif "xmas" in ed_raw:
        formatted = "Globalvision Xmas"
    else:
        match = re.search(r"\d+", ed_raw)
        ed_num = match.group() if match else ed_raw.upper()
        formatted = f"Globalvision {ed_num}"

    if len(parts) > 1:
        stage_name = parts[1].capitalize()
        formatted += f" ({stage_name})"

    return formatted


def format_edition_badge(raw_key: str) -> str:
    ed_raw = raw_key.split("_")[0].lower()
    if "duos" in ed_raw:
        return "DUOS"
    if "xmas" in ed_raw:
        return "XMAS"
    match = re.search(r"\d+", ed_raw)
    if match:
        return match.group()
    return ed_raw.upper()


def normalize_text(text: str) -> str:
    if not text:
        return ""
    nfkd_form = unicodedata.normalize("NFKD", text)
    only_ascii = "".join([c for c in nfkd_form if not unicodedata.combining(c)])
    clean = re.sub(r"[^a-z0-9]", "", only_ascii.lower())
    return clean


def parse_song_entry(song_entry: str):
    raw = str(song_entry).strip()
    inline_url = None
    url_match = re.search(r"(?:\s*\|\s*|\s+)(https?://\S+)\s*$", raw, flags=re.I)
    if url_match:
        inline_url = url_match.group(1).strip()
        raw = raw[: url_match.start()].strip()

    code = raw[:2].upper()
    rest = raw[2:].strip()

    rest = re.sub(r"[-–—]?\s*flag_[a-z]{2}\s*[:\-]?\s*", "", rest, flags=re.I)
    rest = rest.lstrip(" -:–—")

    sender = None
    match = re.search(r"\(([^\)]+)\)\s*$", rest)
    if match:
        sender = match.group(1).strip()
        rest = rest[: match.start()].strip()

    return code, rest, sender, inline_url


def parse_nf_song_entry(song_entry: str):
    match_prefix = re.match(r"^([^\s\-–—]+)\s*[-–—]\s*(.+)$", song_entry.strip())
    if match_prefix:
        code = match_prefix.group(1).upper()
        rest = match_prefix.group(2).strip()
    else:
        parts = song_entry.strip().split(None, 1)
        code = parts[0].upper()
        rest = parts[1].strip() if len(parts) > 1 else ""

    sender = None
    match_sender = re.search(r"\(([^\)]+)\)\s*$", rest)
    if match_sender:
        sender = match_sender.group(1).strip()
        rest = rest[: match_sender.start()].strip()

    return code, rest, sender


def get_nf_song_title_sort_key(song_entry: str, default_artist: str = None) -> str:
    _, song_clean, _ = parse_nf_song_entry(song_entry)
    if default_artist:
        title_only = song_clean.strip()
    else:
        parts = re.split(r"\s+[-–—]\s+", song_clean, maxsplit=1)
        title_only = parts[1].strip() if len(parts) > 1 else song_clean.strip()
    nfkd_form = unicodedata.normalize("NFKD", title_only)
    ascii_title = "".join(c for c in nfkd_form if not unicodedata.combining(c))
    return ascii_title.lower()


def get_senders_list(sender_str: str) -> list:
    if not sender_str:
        return []
    raw_names = re.split(r",|&|\be\b", sender_str, flags=re.I)
    return [name.strip() for name in raw_names if name.strip()]


def should_show_names(user_id: str) -> bool:
    doc = settings_collection.find_one({"user_id": str(user_id)})
    return bool(doc and doc.get("show_names", False))


def format_song_with_flag(song_entry: str, show_names: bool = False, default_sender: str = None) -> str:
    code, song_clean, sender, _ = parse_song_entry(song_entry)
    effective_sender = sender or default_sender
    country_display = get_country_display(code)
    base = f"{country_display} - {song_clean}"
    if show_names and effective_sender:
        base += f" ({effective_sender})"
    return base


def format_nf_song_entry(song_entry: str, default_artist: str = None) -> str:
    _, song_clean, _ = parse_nf_song_entry(song_entry)
    if default_artist:
        return f"{default_artist} - {song_clean}"
    return song_clean


def get_entry_link(data: dict, edition: str, stage: str | None, country_code: str, inline_url: str | None = None) -> str | None:
    if inline_url and re.match(r"^https?://", inline_url, flags=re.I):
        return inline_url

    db_key = f"{edition}_{stage}" if stage else edition
    code_low = country_code.lower()

    # 1. Check MongoDB links collection
    mongo_doc = links_collection.find_one({"category": db_key})
    if mongo_doc and isinstance(mongo_doc.get("links"), dict):
        url = mongo_doc["links"].get(code_low) or mongo_doc["links"].get(country_code.upper())
        if url and re.match(r"^https?://", str(url).strip(), flags=re.I):
            return str(url).strip()

    if stage and edition in data:
        base_doc = links_collection.find_one({"category": edition})
        if base_doc and isinstance(base_doc.get("links"), dict):
            url = base_doc["links"].get(code_low) or base_doc["links"].get(country_code.upper())
            if url and re.match(r"^https?://", str(url).strip(), flags=re.I):
                return str(url).strip()

    # 2. Check data.json optional link dicts ("links", "song_links", "urls")
    ed_data = data.get(edition)
    if isinstance(ed_data, dict):
        for link_key in ("links", "song_links", "urls"):
            links_obj = ed_data.get(link_key)
            if isinstance(links_obj, dict):
                if stage and isinstance(links_obj.get(stage), dict):
                    stage_map = links_obj[stage]
                    url = stage_map.get(code_low) or stage_map.get(country_code.upper())
                    if url and re.match(r"^https?://", str(url).strip(), flags=re.I):
                        return str(url).strip()
                url = links_obj.get(code_low) or links_obj.get(country_code.upper())
                if url and re.match(r"^https?://", str(url).strip(), flags=re.I):
                    return str(url).strip()

    return None


def compute_song_rankings(songs: list, category_votes: dict, mode: str = "m-1"):
    mode = (mode or "m-1").lower()
    fallback_rank = len(songs) + 1
    ranks_per_song = {song: [] for song in songs}
    points_per_song = {song: 0 for song in songs}
    firsts_per_song = {song: 0 for song in songs}

    for user_votes in category_votes.values():
        voted_in_this_ballot = set()
        for pos, num in enumerate(user_votes):
            if 1 <= num <= len(songs):
                song = songs[num - 1]
                rank_val = pos + 1
                ranks_per_song[song].append(rank_val)
                voted_in_this_ballot.add(song)
                if pos < len(ESC_POINTS):
                    points_per_song[song] += ESC_POINTS[pos]
                if rank_val == 1:
                    firsts_per_song[song] += 1

        if mode in ("m-2", "m-3") and category_votes:
            for song in songs:
                if song not in voted_in_this_ballot:
                    ranks_per_song[song].append(fallback_rank)

    results = []
    for song in songs:
        pts = points_per_song[song]
        firsts = firsts_per_song[song]
        r_list = ranks_per_song[song]

        if mode == "m-2":
            avg_val = (sum(r_list) / len(r_list)) if r_list else float(fallback_rank)
            results.append((song, f"{avg_val:.2f}", (avg_val, -pts, -firsts)))
        elif mode == "m-3":
            if len(r_list) > 1:
                mean_r = sum(r_list) / len(r_list)
                variance = sum((x - mean_r) ** 2 for x in r_list) / len(r_list)
                std_val = math.sqrt(variance)
            else:
                std_val = 0.0
            avg_val = (sum(r_list) / len(r_list)) if r_list else float(fallback_rank)
            results.append((song, f"{std_val:.2f}", (-std_val, avg_val, -pts)))
        elif mode == "m-4":
            results.append((song, f"{firsts}", (-firsts, -pts)))
        else:
            results.append((song, f"{pts}", (-pts, -firsts)))

    results.sort(key=lambda item: item[2])
    return [(song, val_str) for song, val_str, _ in results]


def get_mode_label(mode: str) -> str:
    mode = (mode or "m-1").lower()
    return {
        "m-1": "Points (m-1)",
        "m-2": "Average Rank (m-2)",
        "m-3": "Controversy / Std Dev (m-3)",
        "m-4": "1st Places (m-4)",
    }.get(mode, "Points (m-1)")


def _format_entry_line(item: dict, show_meta: bool = False, bold_only_meta: bool = False) -> str:
    badge_raw = item.get("badge")
    if badge_raw is not None:
        badge = f"`{badge_raw}`"
    elif item.get("rank") is not None:
        badge = f"`{int(item['rank']):02d}`"
    else:
        badge = ""

    code = item.get("code", "")
    flag = get_flag_emoji(code) if code else ""
    label = item.get("label", "")
    meta = item.get("meta", "")

    prefix_parts = [p for p in (badge, flag, label) if p]
    line = " ".join(prefix_parts)

    if show_meta and meta:
        if bold_only_meta:
            line += f" **{meta}**"
        else:
            line += f" — **{meta}**"
    elif meta and item.get("force_meta"):
        line += f" — {meta}"

    return line


def _split_lines_into_field_blocks(
    items: list[dict],
    show_meta: bool = False,
    bold_only_meta: bool = False,
    max_chars: int = 1000,
) -> list[tuple[str, str]]:
    blocks = []
    current_lines = []
    current_len = 0
    block_start_idx = 0

    for idx, item in enumerate(items):
        line = _format_entry_line(item, show_meta=show_meta, bold_only_meta=bold_only_meta)
        line_len = len(line) + 1
        if current_lines and (current_len + line_len > max_chars):
            start_lbl = items[block_start_idx].get("range_label") or str(items[block_start_idx].get("rank", block_start_idx + 1))
            end_lbl = items[idx - 1].get("range_label") or str(items[idx - 1].get("rank", idx))
            header = f"{start_lbl}-{end_lbl}" if start_lbl != end_lbl else str(start_lbl)
            blocks.append((header, "\n".join(current_lines)))
            current_lines = [line]
            current_len = len(line)
            block_start_idx = idx
        else:
            current_lines.append(line)
            current_len += line_len

    if current_lines:
        start_lbl = items[block_start_idx].get("range_label") or str(items[block_start_idx].get("rank", block_start_idx + 1))
        end_lbl = items[-1].get("range_label") or str(items[-1].get("rank", len(items)))
        header = f"{start_lbl}-{end_lbl}" if start_lbl != end_lbl else str(start_lbl)
        blocks.append((header, "\n".join(current_lines)))

    return blocks


async def send_unified_embed(
    ctx,
    title: str,
    entries: list[dict],
    target_user=None,
    extra_footer: str = "",
    show_meta: bool = False,
    bold_only_meta: bool = False,
    two_columns: bool = True,
):
    if not entries:
        return

    wide_spacer = "\u200b" + ("\u00A0" * 95)

    embed = discord.Embed(
        title=title[:256],
        description=wide_spacer,
        color=EMBED_ACCENT_COLOR,
        timestamp=datetime.now(timezone.utc),
    )

    if not two_columns or len(entries) <= 4:
        blocks = _split_lines_into_field_blocks(entries, show_meta=show_meta, bold_only_meta=bold_only_meta)
        for header, val in blocks:
            embed.add_field(name=header, value=val, inline=False)
    else:
        mid = (len(entries) + 1) // 2
        left_items = entries[:mid]
        right_items = entries[mid:]

        left_blocks = _split_lines_into_field_blocks(left_items, show_meta=show_meta, bold_only_meta=bold_only_meta)
        right_blocks = _split_lines_into_field_blocks(right_items, show_meta=show_meta, bold_only_meta=bold_only_meta)

        max_rows = max(len(left_blocks), len(right_blocks))
        for r in range(max_rows):
            if r < len(left_blocks):
                l_head, l_val = left_blocks[r]
                embed.add_field(name=l_head, value=l_val, inline=True)
            else:
                embed.add_field(name="\u200b", value="\u200b", inline=True)

            if r < len(right_blocks):
                r_head, r_val = right_blocks[r]
                embed.add_field(name=r_head, value=r_val, inline=True)
            else:
                embed.add_field(name="\u200b", value="\u200b", inline=True)

            if max_rows > 1 and r < max_rows - 1:
                embed.add_field(name="\u200b", value="\u200b", inline=False)

    footer_parts = []
    if target_user:
        footer_parts.append(f"User ID: {target_user.id}")
    if extra_footer:
        footer_parts.append(extra_footer)

    if footer_parts:
        embed.set_footer(text=" | ".join(footer_parts))

    await ctx.send(embed=embed)


class ClogPaginationView(discord.ui.View):
    def __init__(self, embeds: list[discord.Embed], labels: list[str], author_id: int, timeout: float = 180.0):
        super().__init__(timeout=timeout)
        self.embeds = embeds
        self.author_id = author_id
        self.current_page = len(embeds) - 1

        for idx, label in enumerate(labels):
            style = discord.ButtonStyle.primary if idx == self.current_page else discord.ButtonStyle.secondary
            btn = discord.ui.Button(label=label, style=style, custom_id=f"clog_page_{idx}")
            btn.callback = self._make_callback(idx)
            self.add_item(btn)

    def _make_callback(self, page_idx: int):
        async def callback(interaction: discord.Interaction):
            if interaction.user.id != self.author_id:
                await interaction.response.send_message(
                    "Only the user who ran this command can switch pages.", ephemeral=True
                )
                return
            self.current_page = page_idx
            for i, child in enumerate(self.children):
                if isinstance(child, discord.ui.Button):
                    child.style = (
                        discord.ButtonStyle.primary if i == page_idx else discord.ButtonStyle.secondary
                    )
            await interaction.response.edit_message(embed=self.embeds[page_idx], view=self)

        return callback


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
        await ctx.send(
            f"❌ **Syntax error in `data.json`** (line {error.original.lineno}, column {error.original.colno}): please check commas and brackets!"
        )
        return
    await ctx.send(f"⚠️ Command error: `{error}`")


def get_songs_for_edition_stage(data, edition, stage=None):
    edition = edition.lower()
    if edition not in data or edition == "nf":
        return None

    ed_data = data[edition]
    if isinstance(ed_data, dict):
        if stage:
            stage = stage.lower()
            val = ed_data.get(stage)
            return val if isinstance(val, list) else None
        else:
            unique_songs = []
            seen = set()
            for s_list in ed_data.values():
                if not isinstance(s_list, list):
                    continue
                for song in s_list:
                    if song not in seen:
                        seen.add(song)
                        unique_songs.append(song)
            return unique_songs
    elif isinstance(ed_data, list):
        return ed_data
    return None


def resolve_nf_shortcut(data, token: str):
    nf_root = data.get("nf")
    if not isinstance(nf_root, dict):
        return None

    match = re.match(r"^([a-zA-Z]{2})(\d+)(?:-([a-zA-Z0-9_]+))?$", token.strip())
    if not match:
        return None

    country_part = match.group(1).upper()
    ed_num = match.group(2)
    round_part = match.group(3).lower() if match.group(3) else None

    ed_key = f"gsc{ed_num}"
    if ed_key not in nf_root:
        return {"is_nf": True, "error": f"❌ No National Final found for **{format_edition_name(ed_key)}**."}

    ed_nfs = nf_root[ed_key]
    if not isinstance(ed_nfs, dict):
        return {"is_nf": True, "error": f"❌ Invalid NF configuration for `{ed_key}`."}

    real_country = None
    nf_obj = None
    for k, v in ed_nfs.items():
        if k.upper() == country_part:
            real_country = k.upper()
            nf_obj = v
            break

    if not real_country:
        return {"is_nf": True, "error": f"❌ No National Final found for `{country_part}` in **{format_edition_name(ed_key)}**."}

    country_label = COUNTRY_NAMES.get(real_country, real_country)
    flag = get_flag_emoji(real_country)
    ed_title = format_edition_name(ed_key)

    custom_nf_name = nf_obj.get("name") if isinstance(nf_obj, dict) else None
    display_label = f"{flag} {custom_nf_name}" if custom_nf_name else f"{flag} {country_label}"

    sender = None
    artist = None
    songs = []

    if isinstance(nf_obj, dict):
        sender = nf_obj.get("sender")
        artist = nf_obj.get("artist")
        if "rounds" in nf_obj and isinstance(nf_obj["rounds"], dict):
            rounds_dict = nf_obj["rounds"]
            if round_part:
                matched_round = None
                for r_key, r_songs in rounds_dict.items():
                    if r_key.lower() == round_part:
                        matched_round = r_key.lower()
                        songs = r_songs
                        break
                if not matched_round:
                    avail = ", ".join(rounds_dict.keys())
                    return {"is_nf": True, "error": f"❌ Round `{round_part}` not found for {display_label} ({ed_title}). Available: `{avail}`."}
                db_key = f"nf_{ed_key}_{real_country.lower()}_{matched_round}"
                title = f"{ed_title} - {display_label} ({matched_round.upper()})"
            else:
                seen = set()
                for r_songs in rounds_dict.values():
                    for s in r_songs:
                        if s not in seen:
                            seen.add(s)
                            songs.append(s)
                db_key = f"nf_{ed_key}_{real_country.lower()}"
                title = f"{ed_title} - {display_label} (All Entries)"
        else:
            if round_part:
                return {"is_nf": True, "error": f"❌ The National Final {display_label} ({ed_title}) is not divided into rounds."}
            songs = nf_obj.get("songs", [])
            db_key = f"nf_{ed_key}_{real_country.lower()}"
            title = f"{ed_title} - {display_label}"
    elif isinstance(nf_obj, list):
        if round_part:
            return {"is_nf": True, "error": f"❌ The National Final {display_label} ({ed_title}) is not divided into rounds."}
        songs = nf_obj
        db_key = f"nf_{ed_key}_{real_country.lower()}"
        title = f"{ed_title} - {display_label}"

    return {
        "is_nf": True,
        "error": None,
        "edition": ed_key,
        "country_code": real_country,
        "round_name": round_part,
        "songs": songs,
        "sender": sender,
        "artist": artist,
        "db_key": db_key,
        "title": title,
    }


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
        if (
            m.name.lower() == q_lower
            or m.display_name.lower() == q_lower
            or (m.global_name and m.global_name.lower() == q_lower)
        ):
            return m

    for m in ctx.guild.members:
        if (
            q_lower in m.name.lower()
            or q_lower in m.display_name.lower()
            or (q_lower in m.global_name.lower() if m.global_name else False)
        ):
            return m

    return None


@bot.command(name="show")
async def show_cmd(ctx, option: str = None):
    if option and option.lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": True}},
            upsert=True,
        )
        await ctx.send("👁️ **Submitter names ON:** You will now see `(Name)` next to songs in main editions.")
    else:
        await ctx.send("ℹ️ Use `!show names` to enable names or `!hide names` to disable them.")


@bot.command(name="hide")
async def hide_cmd(ctx, option: str = None):
    if option and option.lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": False}},
            upsert=True,
        )
        await ctx.send("🙈 **Submitter names OFF:** Submitter names are now hidden.")
    else:
        await ctx.send("ℹ️ Use `!hide names` to hide names.")


@bot.command(name="not")
async def not_cmd(ctx, *args):
    if len(args) >= 2 and args[0].lower() == "show" and args[1].lower() == "names":
        user_id = str(ctx.author.id)
        settings_collection.update_one(
            {"user_id": user_id},
            {"$set": {"show_names": False}},
            upsert=True,
        )
        await ctx.send("🙈 **Submitter names OFF:** Submitter names are now hidden.")
    else:
        await ctx.send("❌ Unrecognized command.")


@bot.command(name="setlink")
async def setlink_cmd(ctx, edition: str, arg2: str, arg3: str = None):
    if arg3:
        stage = arg2.lower()
        country_code = arg3.upper()
    else:
        stage = None
        country_code = arg2.upper()

    if len(country_code) != 2 or not country_code.isalpha():
        await ctx.send("❌ Invalid country code. Usage: `!setlink gsc1 it https://...` or `!setlink gsc4 final it https://...`")
        return

    if not ctx.message.attachments and not (ctx.message.content):
        await ctx.send("❌ Please provide a valid `http://` or `https://` URL.")
        return

    url_match = re.search(r"(https?://\S+)", ctx.message.content)
    if not url_match:
        await ctx.send("❌ Please provide a valid `http://` or `https://` URL.")
        return

    url = url_match.group(1).strip(">")
    ed_key = edition.lower()
    db_key = f"{ed_key}_{stage}" if stage else ed_key

    links_collection.update_one(
        {"category": db_key},
        {"$set": {f"links.{country_code.lower()}": url}},
        upsert=True,
    )
    await ctx.send(f"✅ Saved link for **{format_edition_name(db_key)}** — {get_flag_emoji(country_code)} `{country_code}`.")


# 1. COMMAND: !codes [edition] or !codes se1 / se1-h1
@bot.command(name="codes")
async def codes(ctx, target: str = None, stage: str = None):
    data = load_json("data.json")
    if not target:
        cats = ", ".join(k for k in data.keys() if k != "nf")
        await ctx.send(f"📋 **Available editions:** `{cats}`\nUse `!codes gsc4`, or `!codes se1` / `!codes se1-h1` for National Finals.")
        return

    show_names = should_show_names(str(ctx.author.id))

    nf_info = resolve_nf_shortcut(data, target)
    if nf_info:
        if nf_info["error"]:
            await ctx.send(nf_info["error"])
            return
        nf_artist = nf_info.get("artist")
        songs = sorted(nf_info["songs"], key=lambda s: get_nf_song_title_sort_key(s, nf_artist))
        nf_sender = nf_info["sender"]
        sender_text = f" • by {nf_sender}" if nf_sender else ""
        title_display = f"{nf_info['title']} • Participants{sender_text}"

        entries = []
        for idx, song in enumerate(songs, start=1):
            code, _, _ = parse_nf_song_entry(song)
            formatted_song = format_nf_song_entry(song, nf_artist)
            entries.append({
                "rank": idx,
                "badge": code,
                "label": formatted_song,
            })

        await send_unified_embed(
            ctx,
            title_display,
            entries,
            extra_footer=f"Total: {len(songs)} (Alphabetical by title)",
            show_meta=False,
            two_columns=False,
        )
        return

    edition = target.lower()
    if edition not in data:
        await ctx.send("❌ Edition not found!")
        return

    ed_data = data[edition]

    if stage:
        stage = stage.lower()
        if isinstance(ed_data, dict):
            if stage not in ed_data:
                stages = ", ".join(k for k, v in ed_data.items() if isinstance(v, list))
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
                if not isinstance(s_list, list):
                    continue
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
        code, _, _, _ = parse_song_entry(song_entry)
        return COUNTRY_NAMES.get(code, code)

    sorted_songs = sorted(songs, key=get_sort_key)
    formatted_edition_title = format_edition_name(raw_key_name)
    title_display = f"{formatted_edition_title} • Participants"

    entries = []
    for idx, song in enumerate(sorted_songs, start=1):
        code, song_clean, sender, _ = parse_song_entry(song)
        country_name = COUNTRY_NAMES.get(code, code)
        label = f"**{country_name}** - {song_clean}"
        if show_names and sender:
            label += f" ({sender})"
        entries.append({
            "rank": idx,
            "badge": code,
            "code": code,
            "label": label,
        })

    await send_unified_embed(
        ctx,
        title_display,
        entries,
        extra_footer=f"Total: {len(sorted_songs)} (Alphabetical)",
        show_meta=False,
        two_columns=False,
    )


# 2. COMMAND: !submit
@bot.command(name="submit")
async def submit(ctx, target: str, *args):
    data = load_json("data.json")

    nf_info = resolve_nf_shortcut(data, target)
    if nf_info:
        if nf_info["error"]:
            await ctx.send(nf_info["error"])
            return
        is_nf = True
        songs = nf_info["songs"]
        nf_sender = nf_info["sender"]
        nf_artist = nf_info.get("artist")
        db_key = nf_info["db_key"]
        base_title = nf_info["title"]
        sender_text = f" • by {nf_sender}" if nf_sender else ""
        title_display = f"{base_title} • Ranking of {ctx.author.display_name}{sender_text}"
        codes_list = args
        ed_data = None
        stage = "nf"

        code_to_index = {}
        for idx, song in enumerate(songs):
            code_part, title_part, _ = parse_nf_song_entry(song)
            code_to_index[code_part.lower()] = idx
            code_to_index[normalize_text(title_part)] = idx
    else:
        is_nf = False
        nf_artist = None
        edition = target.lower()
        if edition not in data:
            await ctx.send("❌ Edition not found!")
            return

        ed_data = data[edition]
        possible_stages = [k for k, v in ed_data.items() if isinstance(v, list)] if isinstance(ed_data, dict) else []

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
        title_display = f"{format_edition_name(db_key)} • Ranking of {ctx.author.display_name}"
        code_to_index = {song[:2].lower(): idx for idx, song in enumerate(songs)} if songs else {}

    if not songs:
        await ctx.send("❌ Invalid edition or stage configuration.")
        return

    total_songs = len(songs)
    clean_codes = [normalize_text(c) if is_nf else c.lower() for c in codes_list]

    if len(clean_codes) != total_songs:
        await ctx.send(f"⚠️ You must include **all {total_songs} entries**! You entered {len(clean_codes)}.")
        return

    if len(set(clean_codes)) != len(clean_codes):
        await ctx.send("⚠️ You cannot vote for the same entry multiple times!")
        return

    invalid_codes = [c for c in clean_codes if c not in code_to_index]
    if invalid_codes:
        await ctx.send(f"⚠️ Invalid code(s) or title(s): `{', '.join(invalid_codes)}`.")
        return

    numbers = [code_to_index[c] + 1 for c in clean_codes]
    user_id = str(ctx.author.id)
    show_names = should_show_names(user_id)

    votes_collection.update_one(
        {"category": db_key},
        {"$set": {f"votes.{user_id}": numbers}},
        upsert=True,
    )

    if not is_nf and isinstance(ed_data, dict) and stage is None:
        for s_name, s_songs in ed_data.items():
            if not isinstance(s_songs, list):
                continue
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
                    upsert=True,
                )

    if is_nf and nf_info["round_name"] is None:
        ed_key = nf_info["edition"]
        c_code = nf_info["country_code"]
        nf_obj = data["nf"][ed_key][c_code]
        if isinstance(nf_obj, dict) and "rounds" in nf_obj:
            for r_name, r_songs in nf_obj["rounds"].items():
                sub_key = f"nf_{ed_key}_{c_code.lower()}_{r_name.lower()}"
                sub_code_to_index = {}
                for idx, song in enumerate(r_songs):
                    cp, tp, _ = parse_nf_song_entry(song)
                    sub_code_to_index[cp.lower()] = idx
                    sub_code_to_index[normalize_text(tp)] = idx

                sub_numbers = []
                for num in numbers:
                    global_song = songs[num - 1]
                    if global_song in r_songs:
                        cp, tp, _ = parse_nf_song_entry(global_song)
                        sub_code = normalize_text(tp) if normalize_text(tp) in sub_code_to_index else cp.lower()
                        sub_numbers.append(sub_code_to_index[sub_code] + 1)
                if sub_numbers:
                    votes_collection.update_one(
                        {"category": sub_key},
                        {"$set": {f"votes.{user_id}": sub_numbers}},
                        upsert=True,
                    )

    entries = []
    for pos, num in enumerate(numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            raw_song = songs[num - 1]
            if is_nf:
                code = nf_info["country_code"]
                label = format_nf_song_entry(raw_song, nf_artist)
            else:
                code, song_clean, sender, _ = parse_song_entry(raw_song)
                label = f"{song_clean} ({sender})" if (show_names and sender) else song_clean
            entries.append({"rank": pos + 1, "code": code, "label": label, "meta": f"{points} pts"})

    await send_unified_embed(
        ctx,
        title_display,
        entries,
        target_user=ctx.author,
        extra_footer="Ranking saved",
        show_meta=False,
    )


# 3. COMMAND: !global [target] [stage|mode] [mode]
@bot.command(name="global", aliases=["top"])
async def global_cmd(ctx, target: str, arg1: str = None, arg2: str = None):
    data = load_json("data.json")

    stage = None
    mode = "m-1"
    for extra in (arg1, arg2):
        if extra:
            low = extra.lower()
            if low in VALID_MODES:
                mode = low
            elif re.match(r"^m-\d+$", low):
                await ctx.send("❌ Invalid mode! Available modes: `m-1` (points), `m-2` (average rank), `m-3` (controversy / std dev), `m-4` (1st places).")
                return
            elif stage is None:
                stage = low

    nf_info = resolve_nf_shortcut(data, target)
    if nf_info:
        if nf_info["error"]:
            await ctx.send(nf_info["error"])
            return
        is_nf = True
        songs = nf_info["songs"]
        db_key = nf_info["db_key"]
        nf_sender = nf_info["sender"]
        nf_artist = nf_info.get("artist")
        base_title = nf_info["title"]
        sender_text = f" • by {nf_sender}" if nf_sender else ""
        title_display = f"{base_title} • Global Leaderboard ({get_mode_label(mode)}){sender_text}"
    else:
        is_nf = False
        nf_artist = None
        edition = target.lower()
        if stage:
            db_key = f"{edition}_{stage}"
            songs = get_songs_for_edition_stage(data, edition, stage)
        else:
            db_key = edition
            songs = get_songs_for_edition_stage(data, edition, None)
        title_display = f"{format_edition_name(db_key)} • Global Leaderboard ({get_mode_label(mode)})"

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    category_votes = get_votes_for_key(db_key)
    if not category_votes:
        await ctx.send(f"📭 No one has voted for {title_display} yet.")
        return

    sorted_ranking = compute_song_rankings(songs, category_votes, mode=mode)
    show_names = should_show_names(str(ctx.author.id))

    entries = []
    for pos, (song, val_str) in enumerate(sorted_ranking, start=1):
        if is_nf:
            code = nf_info["country_code"]
            label = format_nf_song_entry(song, nf_artist)
        else:
            code, song_clean, sender, _ = parse_song_entry(song)
            label = f"{song_clean} ({sender})" if (show_names and sender) else song_clean
        entries.append({"rank": pos, "code": code, "label": label, "meta": val_str})

    await send_unified_embed(
        ctx,
        title_display,
        entries,
        extra_footer=f"Voters: {len(category_votes)} • {get_mode_label(mode)}",
        show_meta=True,
        bold_only_meta=True,
    )


# 3b. COMMAND: !bias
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
                    code, _, sender_str, _ = parse_song_entry(song_entry)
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
    title_display = f"{title_type} • {target_user.display_name}"

    entries = []
    for pos, (key, (avg_pct, count)) in enumerate(sorted_bias, start=1):
        ed_label = "ed." if count == 1 else "eds."
        if mode == "country":
            country_name = COUNTRY_NAMES.get(key, key)
            entries.append({
                "rank": pos,
                "code": key,
                "label": country_name,
                "meta": f"{avg_pct:.1f}% ({count} {ed_label})",
            })
        else:
            entries.append({
                "rank": pos,
                "label": f"👤 {key}",
                "meta": f"{avg_pct:.1f}% ({count} {ed_label})",
            })

    await send_unified_embed(
        ctx,
        title_display,
        entries,
        target_user=target_user,
        extra_footer="Average % across editions",
        show_meta=True,
    )


# 3c. COMMAND: !clog
@bot.command(name="clog")
async def clog_cmd(ctx, *, args: str = None):
    if not args:
        await ctx.send("ℹ️ Usage: `!clog [country] [@user]` or `!clog user [name] [@user]`.")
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
            await ctx.send("⚠️ Please specify a sender name (e.g., `!clog user Mario`).")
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
        await ctx.send("⚠️ Please specify a valid country or sender.")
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

    show_names_val = should_show_names(str(ctx.author.id))

    wins_count = 0
    second_count = 0
    third_count = 0
    last_count = 0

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
        total_songs = len(songs)

        for global_idx, song_entry in enumerate(songs):
            code, song_clean, sender_str, _ = parse_song_entry(song_entry)

            matched = False
            if mode == "country":
                if code == target_code:
                    matched = True
            else:
                senders = get_senders_list(sender_str)
                if any(s.lower() == query.lower() for s in senders):
                    matched = True

            if matched:
                ed_badge = format_edition_badge(edition)
                song_str = f"{song_clean} ({sender_str})" if (show_names_val and sender_str) else song_clean
                if mode == "user":
                    flag_prefix = f"{get_flag_emoji(code)} "
                else:
                    flag_prefix = ""

                if user_has_voted and (global_idx + 1) in user_numbers:
                    user_rank = user_numbers.index(global_idx + 1) + 1
                    ord_str = get_ordinal(user_rank)

                    medal = ""
                    if user_rank == 1:
                        wins_count += 1
                        medal = " 👑"
                    elif user_rank == 2:
                        second_count += 1
                        medal = " 🥈"
                    elif user_rank == 3:
                        third_count += 1
                        medal = " 🥉"
                    elif user_rank == total_songs and total_songs > 3:
                        last_count += 1
                        medal = " 🤡"

                    line_str = f"`{ed_badge}` {flag_prefix}{song_str} - **{ord_str}** /{total_songs}{medal}"
                    results.append((ed_badge, line_str))
                else:
                    line_str = f"`{ed_badge}` {flag_prefix}~~{song_str}~~"
                    results.append((ed_badge, line_str))

    if not results:
        if mode == "country":
            await ctx.send(f"📭 No results found for country `{query}` in any edition.")
        else:
            await ctx.send(f"📭 No results found for sender `{query}` in any edition.")
        return

    if mode == "country":
        c_name = COUNTRY_NAMES.get(target_code, query.upper())
        title_display = f"Entries of {c_name} ranked by {target_user.display_name}"
        thumb_url = get_flag_thumbnail_url(target_code)
    else:
        title_display = f"Entries sent by {query} ranked by {target_user.display_name}"
        thumb_url = None

    summary_line = (
        f"\n**Summary:** 👑 ×{wins_count} • 🥈 ×{second_count} • 🥉 ×{third_count} • 🤡 ×{last_count}"
    )

    page_size = 17
    pages = [results[i : i + page_size] for i in range(0, len(results), page_size)]
    embeds = []
    button_labels = []

    for page in pages:
        first_badge = page[0][0]
        last_badge = page[-1][0]
        btn_label = f"{first_badge}-{last_badge}" if first_badge != last_badge else str(first_badge)
        button_labels.append(btn_label)

        desc_lines = [item[1] for item in page]
        description = "\n".join(desc_lines) + "\n" + summary_line

        embed = discord.Embed(
            title=title_display[:256],
            description=description,
            color=CLOG_ACCENT_COLOR,
        )
        if thumb_url:
            embed.set_thumbnail(url=thumb_url)
        embeds.append(embed)

    if len(embeds) == 1:
        await ctx.send(embed=embeds[0])
    else:
        view = ClogPaginationView(embeds=embeds, labels=button_labels, author_id=ctx.author.id)
        await ctx.send(embed=embeds[-1], view=view)


# 3d. COMMAND: !entry gscxx codicenazione [stage]
@bot.command(name="entry")
async def entry_cmd(ctx, edition: str, country_code: str, stage: str = None):
    data = load_json("data.json")
    ed_key = edition.lower()
    code_target = country_code.upper()
    if code_target == "UK":
        code_target = "GB"

    if ed_key not in data or ed_key == "nf":
        await ctx.send("❌ Edition not found!")
        return

    ed_data = data[ed_key]
    active_stage = stage.lower() if stage else None

    if active_stage:
        db_key = f"{ed_key}_{active_stage}"
        songs = get_songs_for_edition_stage(data, ed_key, active_stage)
    else:
        db_key = ed_key
        songs = get_songs_for_edition_stage(data, ed_key, None)

    if not songs:
        await ctx.send("❌ Edition or stage not found!")
        return

    # Find matching song index (1-based)
    matched_idx = None
    matched_song_raw = None
    for idx, s in enumerate(songs, start=1):
        c_code, _, _, _ = parse_song_entry(s)
        norm_c = "GB" if c_code == "UK" else c_code
        if norm_c == code_target or c_code == country_code.upper():
            matched_idx = idx
            matched_song_raw = s
            break

    if matched_idx is None or matched_song_raw is None:
        await ctx.send(f"❌ No entry found for `{country_code.upper()}` in **{format_edition_name(db_key)}**.")
        return

    _, song_clean, _, inline_url = parse_song_entry(matched_song_raw)
    country_name = COUNTRY_NAMES.get(code_target, COUNTRY_NAMES.get(country_code.upper(), country_code.upper()))
    entry_url = get_entry_link(data, ed_key, active_stage, code_target, inline_url=inline_url)

    category_votes = get_votes_for_key(db_key)
    if not category_votes and isinstance(ed_data, dict) and not active_stage and "final" in ed_data:
        db_key = f"{ed_key}_final"
        songs = get_songs_for_edition_stage(data, ed_key, "final") or songs
        category_votes = get_votes_for_key(db_key)
        for idx, s in enumerate(songs, start=1):
            c_code, _, _, _ = parse_song_entry(s)
            norm_c = "GB" if c_code == "UK" else c_code
            if norm_c == code_target or c_code == country_code.upper():
                matched_idx = idx
                matched_song_raw = s
                _, song_clean, _, inline_url = parse_song_entry(s)
                if not entry_url:
                    entry_url = get_entry_link(data, ed_key, "final", code_target, inline_url=inline_url)
                break

    total_entries = len(songs)
    fallback_rank = total_entries + 1

    # Compute per-song stats across all voters in category_votes
    ranks_by_song = {i: [] for i in range(1, total_entries + 1)}
    pts_by_song = {i: 0 for i in range(1, total_entries + 1)}
    user_ranks_for_target = []  # list of (user_id, rank_pos)

    for uid, ballot in category_votes.items():
        voted_set = set()
        for pos, num in enumerate(ballot):
            if 1 <= num <= total_entries:
                r_val = pos + 1
                ranks_by_song[num].append(r_val)
                voted_set.add(num)
                if pos < len(ESC_POINTS):
                    pts_by_song[num] += ESC_POINTS[pos]
                if num == matched_idx:
                    user_ranks_for_target.append((uid, r_val))
        for s_idx in range(1, total_entries + 1):
            if s_idx not in voted_set:
                ranks_by_song[s_idx].append(fallback_rank)

    # Mean & std dev for target song
    target_ranks = ranks_by_song.get(matched_idx, [])
    if target_ranks:
        mean_pos = sum(target_ranks) / len(target_ranks)
        median_pos = statistics.median(target_ranks)
        std_pos = math.sqrt(sum((x - mean_pos) ** 2 for x in target_ranks) / len(target_ranks)) if len(target_ranks) > 1 else 0.0
    else:
        mean_pos = float(fallback_rank)
        median_pos = float(fallback_rank)
        std_pos = 0.0

    # Mean position rank among all entries (1 = lowest average)
    mean_ranking_order = sorted(
        range(1, total_entries + 1),
        key=lambda i: ((sum(ranks_by_song[i]) / len(ranks_by_song[i])) if ranks_by_song[i] else float(fallback_rank), -pts_by_song[i]),
    )
    mean_rank_place = mean_ranking_order.index(matched_idx) + 1

    # ESC points rank among all entries (1 = highest points)
    esc_ranking_order = sorted(
        range(1, total_entries + 1),
        key=lambda i: (-pts_by_song[i], (sum(ranks_by_song[i]) / len(ranks_by_song[i])) if ranks_by_song[i] else float(fallback_rank)),
    )
    esc_rank_place = esc_ranking_order.index(matched_idx) + 1
    target_pts = pts_by_song.get(matched_idx, 0)

    # Top 5 and Bottom 5 users on this server
    sorted_by_high = sorted(user_ranks_for_target, key=lambda x: x[1])
    sorted_by_low = sorted(user_ranks_for_target, key=lambda x: x[1], reverse=True)

    top_5 = sorted_by_high[:5]
    bottom_5 = sorted_by_low[:5]

    top_5_str = ", ".join(f"<@{uid}> {get_ordinal(r)}" for uid, r in top_5) if top_5 else "No votes yet"
    bottom_5_str = ", ".join(f"<@{uid}> {get_ordinal(r)}" for uid, r in bottom_5) if bottom_5 else "No votes yet"

    title_text = f"{song_clean} ({country_name})"[:256]
    embed = discord.Embed(
        title=title_text,
        url=entry_url if entry_url else discord.Embed.Empty,
        description=f"{format_edition_name(db_key)} • Entry ranking performance.",
        color=ENTRY_ACCENT_COLOR,
    )

    thumb_url = get_flag_thumbnail_url(code_target)
    if thumb_url:
        embed.set_thumbnail(url=thumb_url)

    embed.add_field(
        name="Mean position",
        value=f"**{get_ordinal(mean_rank_place)}** out of {total_entries}\n{mean_pos:.2f} (σ {std_pos:.2f})",
        inline=True,
    )
    embed.add_field(
        name="ESC point system",
        value=f"**{get_ordinal(esc_rank_place)}** out of {total_entries}\n{target_pts} points",
        inline=True,
    )
    embed.add_field(
        name="Median position",
        value=f"{get_ordinal(int(round(median_pos)))}",
        inline=True,
    )

    embed.add_field(
        name="Top 5 users on this server",
        value=top_5_str,
        inline=False,
    )
    embed.add_field(
        name="Bottom 5 users on this server",
        value=bottom_5_str,
        inline=False,
    )

    footer_text = f"Generated using {len(category_votes)} valid rankings."
    if not entry_url:
        footer_text += " • No link set (use !setlink)"
    embed.set_footer(text=footer_text)

    await ctx.send(embed=embed)


# 4. COMMAND: !winners [edition|mode] [mode]
@bot.command(name="winners")
async def winners(ctx, arg1: str = None, arg2: str = None):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    edition = None
    mode = "m-1"
    for item in (arg1, arg2):
        if item:
            low = item.lower()
            if low in VALID_MODES:
                mode = low
            elif re.match(r"^m-\d+$", low):
                await ctx.send("❌ Invalid mode! Available modes: `m-1` (points), `m-2` (average rank), `m-3` (controversy / std dev), `m-4` (1st places).")
                return
            elif edition is None:
                edition = low

    show_names = should_show_names(str(ctx.author.id))

    if edition:
        ed_key = edition
        nf_root = data.get("nf", {})
        ed_nfs = nf_root.get(ed_key)

        if not isinstance(ed_nfs, dict) or not ed_nfs:
            await ctx.send(f"📭 No National Finals found for **{format_edition_name(ed_key)}**.")
            return

        formatted_ed = format_edition_name(ed_key)
        title_display = f"{formatted_ed} • National Final Winners ({get_mode_label(mode)})"

        sorted_ed_nfs = sorted(
            ed_nfs.items(),
            key=lambda item: (
                item[1].get("name", COUNTRY_NAMES.get(item[0].upper(), item[0])).lower()
                if isinstance(item[1], dict)
                else COUNTRY_NAMES.get(item[0].upper(), item[0]).lower()
            ),
        )

        entries = []
        for idx, (nf_country, nf_obj) in enumerate(sorted_ed_nfs, start=1):
            country_name = COUNTRY_NAMES.get(nf_country.upper(), nf_country)
            custom_nf_name = nf_obj.get("name") if isinstance(nf_obj, dict) else None
            display_country_label = custom_nf_name if custom_nf_name else country_name
            nf_sender = nf_obj.get("sender") if isinstance(nf_obj, dict) else None
            nf_artist = nf_obj.get("artist") if isinstance(nf_obj, dict) else None

            sender_suffix = f" ({nf_sender})" if nf_sender else ""

            songs = []
            category_votes = {}

            if isinstance(nf_obj, dict) and "rounds" in nf_obj and isinstance(nf_obj["rounds"], dict):
                rounds_dict = nf_obj["rounds"]
                if "final" in rounds_dict:
                    songs = rounds_dict["final"]
                    category_votes = get_votes_for_key(f"nf_{ed_key}_{nf_country.lower()}_final")

                if not category_votes:
                    seen = set()
                    for r_songs in rounds_dict.values():
                        for s in r_songs:
                            if s not in seen:
                                seen.add(s)
                                songs.append(s)
                    category_votes = get_votes_for_key(f"nf_{ed_key}_{nf_country.lower()}")
            elif isinstance(nf_obj, dict):
                songs = nf_obj.get("songs", [])
                category_votes = get_votes_for_key(f"nf_{ed_key}_{nf_country.lower()}")
            elif isinstance(nf_obj, list):
                songs = nf_obj
                category_votes = get_votes_for_key(f"nf_{ed_key}_{nf_country.lower()}")

            if category_votes and songs:
                sorted_ranking = compute_song_rankings(songs, category_votes, mode=mode)
                if sorted_ranking:
                    winner_song, winner_val = sorted_ranking[0]
                    song_display = format_nf_song_entry(winner_song, nf_artist)
                    entries.append({
                        "rank": idx,
                        "code": nf_country.upper(),
                        "label": f"**{display_country_label}**{sender_suffix}: {song_display}",
                        "meta": winner_val,
                    })
            else:
                entries.append({
                    "rank": idx,
                    "code": nf_country.upper(),
                    "label": f"**{display_country_label}**{sender_suffix}: *No votes*",
                    "meta": "0",
                })

        await send_unified_embed(
            ctx,
            title_display,
            entries,
            extra_footer=get_mode_label(mode),
            show_meta=True,
            bold_only_meta=True,
        )
        return

    entries = []
    idx = 0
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
            sorted_ranking = compute_song_rankings(songs, category_votes, mode=mode)
            if sorted_ranking:
                idx += 1
                winner_song, winner_val = sorted_ranking[0]
                code, song_clean, sender, _ = parse_song_entry(winner_song)
                formatted_edition_title = format_edition_name(ed_name)
                sender_str = f" ({sender})" if (show_names and sender) else ""
                entries.append({
                    "rank": idx,
                    "code": code,
                    "label": f"**{formatted_edition_title}**: {song_clean}{sender_str}",
                    "meta": winner_val,
                })

    if not entries:
        await ctx.send("📭 No votes have been cast in any edition yet.")
        return

    await send_unified_embed(
        ctx,
        f"Globalvision • Winners ({get_mode_label(mode)})",
        entries,
        extra_footer=get_mode_label(mode),
        show_meta=True,
        bold_only_meta=True,
    )


# 5. COMMAND: !pwinners (!pwinners [user] or !pwinners gsc1 [user])
@bot.command(name="pwinners")
async def pwinners(ctx, *, args: str = None):
    data = load_json("data.json")
    if not data:
        await ctx.send("📭 No editions available.")
        return

    nf_edition = None
    user_query = None

    if args:
        parts = args.strip().split(None, 1)
        first_token = parts[0].lower()
        if re.match(r"^gsc\d+$", first_token):
            nf_edition = first_token
            if len(parts) > 1:
                user_query = parts[1].strip()
        else:
            user_query = args.strip()

    if user_query:
        target_user = find_member(ctx, user_query)
        if not target_user:
            await ctx.send(f"❌ User `{user_query}` not found in this server!")
            return
    else:
        target_user = ctx.author

    user_id = str(target_user.id)

    if nf_edition:
        nf_root = data.get("nf", {})
        ed_nfs = nf_root.get(nf_edition)

        if not isinstance(ed_nfs, dict) or not ed_nfs:
            await ctx.send(f"📭 No National Finals found for **{format_edition_name(nf_edition)}**.")
            return

        formatted_ed = format_edition_name(nf_edition)
        title_display = f"{formatted_ed} • Personal NF Winners of {target_user.display_name}"

        sorted_ed_nfs = sorted(
            ed_nfs.items(),
            key=lambda item: (
                item[1].get("name", COUNTRY_NAMES.get(item[0].upper(), item[0])).lower()
                if isinstance(item[1], dict)
                else COUNTRY_NAMES.get(item[0].upper(), item[0]).lower()
            ),
        )

        entries = []
        idx = 0
        for nf_country, nf_obj in sorted_ed_nfs:
            country_name = COUNTRY_NAMES.get(nf_country.upper(), nf_country)
            custom_nf_name = nf_obj.get("name") if isinstance(nf_obj, dict) else None
            display_country_label = custom_nf_name if custom_nf_name else country_name
            nf_sender = nf_obj.get("sender") if isinstance(nf_obj, dict) else None
            nf_artist = nf_obj.get("artist") if isinstance(nf_obj, dict) else None

            sender_suffix = f" ({nf_sender})" if nf_sender else ""

            songs = []
            category_votes = {}

            if isinstance(nf_obj, dict) and "rounds" in nf_obj and isinstance(nf_obj["rounds"], dict):
                rounds_dict = nf_obj["rounds"]
                if "final" in rounds_dict:
                    songs = rounds_dict["final"]
                    category_votes = get_votes_for_key(f"nf_{nf_edition}_{nf_country.lower()}_final")

                if not category_votes or user_id not in category_votes:
                    seen = set()
                    songs = []
                    for r_songs in rounds_dict.values():
                        for s in r_songs:
                            if s not in seen:
                                seen.add(s)
                                songs.append(s)
                    category_votes = get_votes_for_key(f"nf_{nf_edition}_{nf_country.lower()}")
            elif isinstance(nf_obj, dict):
                songs = nf_obj.get("songs", [])
                category_votes = get_votes_for_key(f"nf_{nf_edition}_{nf_country.lower()}")
            elif isinstance(nf_obj, list):
                songs = nf_obj
                category_votes = get_votes_for_key(f"nf_{nf_edition}_{nf_country.lower()}")

            if category_votes and user_id in category_votes and songs:
                user_numbers = category_votes[user_id]
                if user_numbers and user_numbers[0] <= len(songs):
                    idx += 1
                    song_display = format_nf_song_entry(songs[user_numbers[0] - 1], nf_artist)
                    entries.append({
                        "rank": idx,
                        "code": nf_country.upper(),
                        "label": f"**{display_country_label}**{sender_suffix}: {song_display}",
                        "meta": "12 pts",
                    })

        if not entries:
            await ctx.send(f"📭 {target_user.display_name} hasn't submitted any National Final rankings for **{formatted_ed}** yet!")
            return

        await send_unified_embed(ctx, title_display, entries, target_user=target_user, show_meta=False)
        return

    show_names = should_show_names(str(ctx.author.id))
    entries = []
    idx = 0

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
            if user_numbers:
                top_song_num = user_numbers[0]
                if top_song_num <= len(songs):
                    idx += 1
                    code, song_clean, sender, _ = parse_song_entry(songs[top_song_num - 1])
                    formatted_edition_title = format_edition_name(edition)
                    sender_str = f" ({sender})" if (show_names and sender) else ""
                    entries.append({
                        "rank": idx,
                        "code": code,
                        "label": f"**{formatted_edition_title}**: {song_clean}{sender_str}",
                        "meta": "12 pts",
                    })

    if not entries:
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted any rankings yet!")
        return

    await send_unified_embed(
        ctx,
        f"Personal Winners • {target_user.display_name}",
        entries,
        target_user=target_user,
        show_meta=False,
    )


# 6. COMMAND: !view
@bot.command(name="view")
async def view_edition(ctx, target: str, *args):
    data = load_json("data.json")

    nf_info = resolve_nf_shortcut(data, target)
    if nf_info:
        if nf_info["error"]:
            await ctx.send(nf_info["error"])
            return
        is_nf = True
        songs = nf_info["songs"]
        nf_sender = nf_info["sender"]
        nf_artist = nf_info.get("artist")
        db_key = nf_info["db_key"]
        base_title = nf_info["title"]
        sender_text = f" • by {nf_sender}" if nf_sender else ""
        user_query = " ".join(args) if args else None
    else:
        is_nf = False
        nf_artist = None
        nf_sender = None
        edition = target.lower()
        if edition not in data:
            await ctx.send("❌ Edition not found!")
            return

        ed_data = data[edition]
        possible_stages = [k for k, v in ed_data.items() if isinstance(v, list)] if isinstance(ed_data, dict) else []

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
        base_title = format_edition_name(db_key)
        sender_text = ""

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
        await ctx.send(f"📭 {target_user.display_name} hasn't submitted a ranking for {base_title} yet!")
        return

    show_names = should_show_names(str(ctx.author.id))
    user_numbers = category_votes[user_id]
    title_display = f"{base_title} • Ranking of {target_user.display_name}{sender_text}"

    entries = []
    for pos, num in enumerate(user_numbers):
        points = ESC_POINTS[pos] if pos < len(ESC_POINTS) else 0
        if num <= len(songs):
            raw_song = songs[num - 1]
            if is_nf:
                code = nf_info["country_code"]
                label = format_nf_song_entry(raw_song, nf_artist)
            else:
                code, song_clean, sender, _ = parse_song_entry(raw_song)
                label = f"{song_clean} ({sender})" if (show_names and sender) else song_clean
            entries.append({"rank": pos + 1, "code": code, "label": label, "meta": f"{points} pts"})

    await send_unified_embed(
        ctx,
        title_display,
        entries,
        target_user=target_user,
        show_meta=False,
    )


# Run bot
bot.run(os.getenv("DISCORD_TOKEN"))
