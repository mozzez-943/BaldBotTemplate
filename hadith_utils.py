import json
import re
import sqlite3
import discord

DB_PATH = "hadiths.db"

# Grade strength tiers: (tier_key, label, emoji, color_hex)
GRADE_TIERS = {
    "sahih": ("sahih", "Sahih (Authentic)", "🟢", 0x2ECC71),
    "hasan": ("hasan", "Hasan (Good)", "🔵", 0x3498DB),
    "daif": ("daif", "Da'if (Weak)", "🟠", 0xE67E22),
    "mawdu": ("mawdu", "Mawdu' / Rejected", "🔴", 0xE74C3C),
    "ungraded": ("ungraded", "Ungraded", "⚪", 0x95A5A6),
}


def clean_english_text(text: str | None) -> str:
    """Strips basic HTML tags and normalizes whitespace in English hadith text."""
    if not text:
        return ""
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"</?p>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def clean_arabic_text(text: str | None) -> str:
    """Strips Sunnah.com inline markup tags from Arabic hadith text."""
    if not text:
        return ""
    text = re.sub(r"\[/?(?:prematn|matn|postmatn|narrator[^\]]*)\]", "", text)
    return re.sub(r"\s{2,}", " ", text).strip()


def classify_grade(raw_grade: str | None) -> tuple[str, str, str, int, str]:
    """
    Parses englishgrade1 (plain text or JSON array) and returns:
    (tier_key, tier_label, emoji, color_hex, display_grade)
    """
    if not raw_grade or not raw_grade.strip():
        tier = GRADE_TIERS["ungraded"]
        return (*tier, "Ungraded")

    display_grade = raw_grade.strip().rstrip("]")
    if display_grade.startswith("["):
        try:
            parsed = json.loads(raw_grade)
            if isinstance(parsed, list) and parsed:
                parts = []
                for entry in parsed:
                    g = entry.get("grade", "")
                    by = entry.get("graded_by", "")
                    parts.append(f"{g} ({by})" if by else g)
                display_grade = "; ".join(p for p in parts if p) or "Ungraded"
        except json.JSONDecodeError:
            pass

    lower = display_grade.lower()
    if any(k in lower for k in ("mawdu", "fabricated", "batil", "munkar")):
        tier = GRADE_TIERS["mawdu"]
    elif any(k in lower for k in ("da'if", "da’if", "daif", "weak", "ḍaʿīf")):
        tier = GRADE_TIERS["daif"]
    elif any(k in lower for k in ("sahih", "ṣaḥīḥ", "muttafaqun")):
        tier = GRADE_TIERS["sahih"]
    elif any(k in lower for k in ("hasan", "ḥasan", "qawi")):
        tier = GRADE_TIERS["hasan"]
    else:
        tier = GRADE_TIERS["ungraded"]

    return (*tier, display_grade)


def _get_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def get_hadith(collection: str, hadith_number: str) -> dict | None:
    """Fetches a single hadith by collection and hadithNumber."""
    with _get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM hadiths WHERE LOWER(collection) = LOWER(?) AND hadithNumber = ? LIMIT 1",
            (collection.strip(), hadith_number.strip()),
        ).fetchone()
        return dict(row) if row else None


def get_random_hadith(collection: str | None = None) -> dict | None:
    """
    Fetches a random hadith, prioritizing Sahih (or Muttafaqun 'alayh) grades.
    Falls back to any hadith in the collection if no Sahih-graded entry exists.
    """
    sahih_filter = (
        "(LOWER(englishgrade1) LIKE '%sahih%' "
        "OR LOWER(englishgrade1) LIKE '%muttafaqun%' "
        "OR LOWER(englishgrade1) LIKE '%ṣaḥīḥ%')"
    )
    with _get_conn() as conn:
        if collection:
            col = collection.strip()
            row = conn.execute(
                f"SELECT * FROM hadiths WHERE LOWER(collection) = LOWER(?) AND {sahih_filter} ORDER BY RANDOM() LIMIT 1",
                (col,),
            ).fetchone()
            if not row:
                row = conn.execute(
                    "SELECT * FROM hadiths WHERE LOWER(collection) = LOWER(?) ORDER BY RANDOM() LIMIT 1",
                    (col,),
                ).fetchone()
        else:
            row = conn.execute(
                f"SELECT * FROM hadiths WHERE {sahih_filter} ORDER BY RANDOM() LIMIT 1"
            ).fetchone()
        return dict(row) if row else None


def search_hadiths(query: str, limit: int = 25) -> list[dict]:
    """Searches hadiths by keywords in englishText or englishBabName."""
    terms = [t.strip() for t in query.split() if t.strip()]
    if not terms:
        return []

    where_clauses = []
    params = []
    for term in terms:
        like = f"%{term}%"
        where_clauses.append("(englishText LIKE ? OR englishBabName LIKE ?)")
        params.extend([like, like])

    sql = f"SELECT * FROM hadiths WHERE {' AND '.join(where_clauses)} LIMIT ?"
    params.append(limit)

    with _get_conn() as conn:
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def build_hadith_embed(row: dict) -> discord.Embed:
    """Builds a Discord Embed for a single hadith, styled by grade strength."""
    _, tier_label, emoji, color, display_grade = classify_grade(row.get("englishgrade1"))

    collection = row["collection"].title()
    hadith_num = row["hadithNumber"]
    eng_text = clean_english_text(row.get("englishText"))
    if len(eng_text) > 3800:
        eng_text = eng_text[:3797] + "..."

    embed = discord.Embed(
        title=f"{emoji} {collection} — Hadith #{hadith_num}",
        description=eng_text or "*No English text available.*",
        color=color,
    )

    chapter = row.get("englishBabName") or "N/A"
    if len(chapter) > 256:
        chapter = chapter[:253] + "..."
    embed.add_field(
        name=f"Book {row['bookNumber']} — Chapter",
        value=chapter,
        inline=True,
    )
    embed.add_field(
        name="Grade",
        value=f"{emoji} **{tier_label}**\n`{display_grade[:100]}`",
        inline=True,
    )

    ar_text = clean_arabic_text(row.get("arabicText"))
    if ar_text:
        if len(ar_text) > 1000:
            ar_text = ar_text[:997] + "..."
        embed.add_field(name="Arabic", value=ar_text, inline=False)

    embed.set_footer(
        text=f"Collection: {row['collection']} | Book {row['bookNumber']} | URN {row['englishURN']}"
    )
    return embed


def build_search_preview_embed(
    query: str, results: list[dict], page: int = 0, per_page: int = 5
) -> discord.Embed:
    """Builds a compact preview list embed for keyword search results."""
    total = len(results)
    total_pages = max(1, (total + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    start = page * per_page
    slice_rows = results[start : start + per_page]

    embed = discord.Embed(
        title=f"Hadith Search: \"{query}\"",
        description=f"Showing {start + 1}–{start + len(slice_rows)} of {total} matches. Use the buttons below to view a hadith.",
        color=0x5865F2,
    )

    for idx, row in enumerate(slice_rows, start=start + 1):
        _, _, emoji, _, display_grade = classify_grade(row.get("englishgrade1"))
        snippet = clean_english_text(row.get("englishText")).replace("\n", " ")
        if len(snippet) > 140:
            snippet = snippet[:137] + "..."
        embed.add_field(
            name=f"{idx}. {emoji} {row['collection'].title()} #{row['hadithNumber']} ({display_grade[:40]})",
            value=snippet or "*No English text.*",
            inline=False,
        )

    embed.set_footer(text=f"Page {page + 1}/{total_pages}")
    return embed


class HadithSearchView(discord.ui.View):
    """Interactive pagination + selection view for hadith search previews."""

    def __init__(self, query: str, results: list[dict], per_page: int = 5):
        super().__init__(timeout=120)
        self.query = query
        self.results = results
        self.per_page = per_page
        self.page = 0
        self.total_pages = max(1, (len(results) + per_page - 1) // per_page)
        self._rebuild_select()

    def _rebuild_select(self):
        # Remove any existing select menu before re-adding for the current page
        for item in list(self.children):
            if isinstance(item, discord.ui.Select):
                self.remove_item(item)

        start = self.page * self.per_page
        slice_rows = self.results[start : start + self.per_page]
        options = []
        for idx, row in enumerate(slice_rows, start=start):
            _, _, emoji, _, _ = classify_grade(row.get("englishgrade1"))
            label = f"{row['collection'].title()} #{row['hadithNumber']}"[:100]
            desc = clean_english_text(row.get("englishText")).replace("\n", " ")[:95]
            options.append(
                discord.SelectOption(
                    label=label,
                    description=desc or "View hadith",
                    emoji=emoji,
                    value=str(idx),
                )
            )

        if options:
            select = discord.ui.Select(
                placeholder="Select a hadith to view in full...",
                options=options,
            )
            select.callback = self._on_select
            self.add_item(select)

    async def _on_select(self, interaction: discord.Interaction):
        idx = int(interaction.data["values"][0])
        embed = build_hadith_embed(self.results[idx])
        await interaction.response.send_message(embed=embed)

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary)
    async def prev_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page > 0:
            self.page -= 1
            self._rebuild_select()
        embed = build_search_preview_embed(self.query, self.results, self.page, self.per_page)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        if self.page < self.total_pages - 1:
            self.page += 1
            self._rebuild_select()
        embed = build_search_preview_embed(self.query, self.results, self.page, self.per_page)
        await interaction.response.edit_message(embed=embed, view=self)
