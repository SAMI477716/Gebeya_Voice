"""Crops and markets the pilot recognises, with accepted spellings.

Pilot scope follows the UI prototype (docs/ui_prototype_code.html): teff, maize, onion,
coffee; Adama, Meki, Shashamene, Jimma. Hawassa is recognised because it is the example
location in the project brief, but no demo listings or prices exist for it.

The spellings are a starting point, not a verified lexicon. Stage 3 extends them and a
fluent Amharic speaker should review them.
"""

from __future__ import annotations

from db.models import AliasSet

CROPS: tuple[AliasSet, ...] = (
    AliasSet("teff", "Teff", "ጤፍ",
             ("white teff", "ነጭ ጤፍ", "red teff", "ቀይ ጤፍ")),
    AliasSet("maize", "Maize", "በቆሎ",
             ("yellow maize", "white maize", "corn", "ቢጫ በቆሎ", "ነጭ በቆሎ")),
    AliasSet("onion", "Onion", "ሽንኩርት",
             ("red onion", "ቀይ ሽንኩርት")),
    AliasSet("coffee", "Coffee", "ቡና",
             ("washed coffee", "የታጠበ ቡና")),
    AliasSet("beloke", "Beloke", "ቦሎቄ",
             ("beloke", "boloqe", "በሎቄ", "በሎቆ")),
    AliasSet("wheat", "Wheat", "ስንዴ",
             ("sinde", "snde", "wheat")),
    AliasSet("berbere", "Berbere", "በርበሬ",
             ("berbere", "barbare")),
    AliasSet("garlic", "Garlic", "ነጭ ሽንኩርት",
             ("nech shinkurt", "nech shnkurt", "white garlic", "garlic")),
    AliasSet("lentils", "Lentils", "ምስር",
             ("misir", "misr", "lentil")),
    AliasSet("ginger", "Ginger", "ዝንጅብል",
             ("zinjibil", "znjbl", "ginger")),
)

MARKETS: tuple[AliasSet, ...] = (
    AliasSet("adama", "Adama", "አዳማ", ("adama market", "አዳማ ገበያ")),
    AliasSet("meki", "Meki", "መቂ", ("meki market", "መቂ ገበያ")),
    AliasSet("shashamene", "Shashamene", "ሻሸመኔ",
             ("shashemene", "shashemane", "shashamene market", "ሻሸመኔ ገበያ")),
    AliasSet("jimma", "Jimma", "ጅማ", ("jima", "jimma market", "ጅማ ገበያ")),
    AliasSet("hawassa", "Hawassa", "ሀዋሳ",
             ("awassa", "hawasa", "hawassa market", "ሃዋሳ", "ሐዋሳ", "ሀዋሳ ገበያ")),
)
