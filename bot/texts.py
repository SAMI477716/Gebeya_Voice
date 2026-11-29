"""Bot wording (Amharic first, English second). Amharic needs fluent-speaker review."""

from services.display import Message

BTN_SELL = "ምርት ለመሸጥ · Sell"
BTN_FIND = "ምርት ፈልግ · Find"
BTN_PRICE = "ዋጋ · Prices"
BTN_MINE = "የእኔ ዝርዝሮች · My listings"

WELCOME = Message(
    "Welcome to Gebeya Voice. Sell your crops by voice or text, find products, and check recorded "
    "prices. Nothing is saved until you confirm it.",
    "እንኳን ወደ ገበያ ድምፅ በደህና መጡ። ምርትዎን በድምፅ ወይም በጽሑፍ ይመዝግቡ፣ ምርት ይፈልጉ፣ የተመዘገበ ዋጋም ይመልከቱ። "
    "እስኪያረጋግጡ ድረስ ምንም አይቀመጥም።",
)
HELP = Message(
    "Choose an action with the buttons:\n"
    "- Sell: send a voice message or type what you want to sell\n"
    "- Find: look for a crop in a market\n"
    "- Prices: see the latest recorded price\n"
    "- My listings: see or withdraw your listings\n"
    "/app opens the Mini App, /cancel stops what you are doing.",
    "በአዝራሮቹ(በButton) ይምረጡ፦\n"
    "- ምርት ለመሸጥ፦ የሚሸጡትን በድምፅ ወይም በጽሑፍ ይላኩ\n"
    "- ምርት ፈልግ፦ በአንድ ገበያ ውስጥ ሰብል ይፈልጉ\n"
    "- ዋጋ፦ የመጨረሻውን የተመዘገበ ዋጋ ይመልከቱ\n"
    "- የእኔ ዝርዝሮች፦ ዝርዝሮችዎን ይመልከቱ ወይም ያስወግዱ\n"
    "/app ሚኒ አፕን ይከፍታል፤ /cancel የሚያደርጉትን ያቆማል።",
)
CHOOSE_ACTION = Message("Please choose what you want to do with the buttons below.",
                        "እባክዎ ከታች ካሉት አዝራሮች ምን ማድረግ እንደሚፈልጉ ይምረጡ።")
HOW_TO_SELL = Message(
    "Send a voice message or type what you want to sell. Example: \"20 quintals of maize in Adama, "
    "3800 birr per quintal\".",
    "የሚሸጡትን በድምፅ መልዕክት ወይም በጽሑፍ ይላኩ። ለምሳሌ፦ «20 ኩንታል በቆሎ አዳማ፣ በኩንታል 3800 ብር»።",
)
HOW_TO_FIND = Message(
    "Tell me what you are looking for, by voice or text. Example: \"maize in Hawassa\".",
    "ምን እንደሚፈልጉ በድምፅ ወይም በጽሑፍ ይንገሩኝ። ለምሳሌ፦ «በቆሎ ሀዋሳ»።",
)
HOW_TO_PRICE = Message(
    "Which crop price do you want? Example: \"teff price in Adama\".",
    "የየትኛው ሰብል ዋጋ ይፈልጋሉ? ለምሳሌ፦ «የጤፍ ዋጋ አዳማ»።",
)
LISTENING = Message("Listening to your voice message...", "የድምፅ መልዕክትዎን በማዳመጥ ላይ...")
HEARD = Message("I heard:", "የሰማሁት፦")
CHECK = Message("Please check these details. Nothing is saved until you confirm.",
                "እባክዎ ዝርዝሩን ያረጋግጡ። እስኪያረጋግጡ ድረስ ምንም አይቀመጥም።")
STILL_NEEDED = Message("Still needed before you can confirm:", "ለማረጋገጥ የሚያስፈልጉ፦")
SAVED = Message("Saved. Buyers can now find this listing.", "ተመዝግቧል። ገዢዎች አሁን ይህን ዝርዝር ማግኘት ይችላሉ።")
CANCELLED = Message("Cancelled. Nothing was saved.", "ተሰርዟል። ምንም አልተቀመጠም።")
ALREADY_DONE = Message("This request was already handled.", "ይህ ጥያቄ አስቀድሞ ተስተናግዷል።")
STOPPED = Message("Stopped. Choose an action below.", "ቆሟል። ከታች ይምረጡ።")
NOT_ALLOWED = Message("Listing is limited to approved demo users for now. You can still search and see prices.",
                      "መመዝገብ ለጊዜው ለተፈቀደላቸው የሙከራ ተጠቃሚዎች ብቻ ነው። መፈለግና ዋጋ ማየት ይችላሉ።")
TYPE_VALUE = Message("Type the new value, or send /cancel to stop.", "አዲሱን ዋጋ ይጻፉ፤ ለማቆም /cancel ይላኩ።")
TYPE_ONLY = Message("Please type the new value (voice is not used for corrections).",
                    "እባክዎ አዲሱን ዋጋ በጽሑፍ ይጻፉ።")
PICK_VALUE = Message("Choose the correct value:", "ትክክለኛውን ይምረጡ፦")
VOICE_TOO_LONG = Message("That voice message is too long. Please keep it under 3 minutes.",
                         "ይህ የድምፅ መልዕክት በጣም ረጅም ነው። እባክዎ ከ3 ደቂቃ በታች ያድርጉት።")
VOICE_FAILED = Message("I could not use that voice message. Please try again or type it.",
                       "ይህን የድምፅ መልዕክት መጠቀም አልተቻለም። እባክዎ እንደገና ይሞክሩ ወይም ይጻፉት።")
TOO_FAST = Message("Too many voice messages. Please wait a minute.", "ብዙ የድምፅ መልዕክቶች ተልከዋል። እባክዎ ትንሽ ይጠብቁ።")
SOMETHING_WRONG = Message("Something went wrong. Please try again.", "ችግር ተፈጥሯል። እባክዎ እንደገና ይሞክሩ።")
FIX_VALUES = Message("Some values need fixing:", "አንዳንድ ዋጋዎች መስተካከል አለባቸው፦")
NO_LISTINGS = Message("You have no listings yet. Tap Sell to add one.", "እስካሁን ዝርዝር የለዎትም። ለመጨመር «ምርት ለመሸጥ» ይጫኑ።")
YOUR_LISTINGS = Message("Your listings:", "የእርስዎ ዝርዝሮች፦")
WITHDRAW_ASK = Message("Withdraw this listing? Buyers will no longer find it.",
                       "ይህ ዝርዝር ይወገድ? ገዢዎች ከዚያ በኋላ አያገኙትም።")
WITHDRAWN = Message("Withdrawn. Buyers can no longer find this listing.", "ተወግዷል። ገዢዎች ይህን ዝርዝር ከአሁን በኋላ አያገኙትም።")
NO_MINIAPP = Message("The Mini App is not set up yet.", "ሚኒ አፕ እስካሁን አልተዘጋጀም።")
OPEN_APP = Message("Open the Mini App:", "ሚኒ አፕን ይክፈቱ፦")
SHOWING_FIRST = Message("Showing the first {n}.", "የመጀመሪያዎቹ {n} ይታያሉ።")

BTN_CONFIRM = "አረጋግጥ · Confirm"
BTN_CANCEL = "ሰርዝ · Cancel"
BTN_CLEAR = "አጽዳ · Clear"
BTN_WITHDRAW = "አስወግድ · Withdraw"
BTN_YES = "አዎ · Yes"
BTN_NO = "አይ · No"
BTN_OPEN_APP = "ሚኒ አፕ · Mini App"

FIELD_LABELS: dict[str, Message] = {
    "crop": Message("Crop", "ሰብል"),
    "quantity": Message("Quantity", "መጠን"),
    "unit": Message("Unit", "መለኪያ"),
    "market": Message("Market", "ገበያ"),
    "asking_price": Message("Asking price (ETB)", "የመጠየቂያ ዋጋ (ብር)"),
    "listing_date": Message("Date", "ቀን"),
}
NOT_STATED = Message("not stated", "አልተጠቀሰም")
UNCLEAR = Message("unclear", "ግልጽ አይደለም")
MAYBE = Message("maybe", "ምናልባት")
