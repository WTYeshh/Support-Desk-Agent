"""Synthetic dataset generator for Support Desk Agent.

Generates:
1. data/tickets.csv (~1,200 harder, realistic support tickets across 8 intents)
2. data/faq.csv (32 FAQ entries, 4 per intent)
"""

from pathlib import Path
import random
import yaml
import pandas as pd


ROOT_DIR = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    with open(ROOT_DIR / "config.yaml", "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


FAQ_ENTRIES = [
    # delivery_status (1-4)
    (1, "delivery_status", "How can I track my order?",
     "Open My Orders in your account and click 'Track Package' to view real-time courier updates. You also receive a tracking link via SMS and email once your order ships."),
    (2, "delivery_status", "Why is my delivery delayed?",
     "Deliveries usually take 3-5 business days, but weather, customs, or high seasonal volume can add 1-2 days. If your tracking has not updated for 48 hours, contact support with your order ID."),
    (3, "delivery_status", "My tracking says delivered but I have not received the package.",
     "Please check with neighbors, building reception, or around your porch first, as carriers sometimes mark items delivered early. If it does not appear within 24 hours, reach out for a replacement or refund."),
    (4, "delivery_status", "Can I change my delivery address after placing an order?",
     "You can update the shipping address within 2 hours of placing the order from My Orders > Edit Address. Once the courier picks up the parcel, address changes are no longer possible."),

    # refund_request (5-8)
    (5, "refund_request", "How do I request a refund?",
     "Go to My Orders, select the item, and click 'Return & Refund'. Once the returned item is picked up and inspected, the refund is credited to your original payment method in 5-7 business days."),
    (6, "refund_request", "What is your return and refund window?",
     "Most items can be returned within 30 days of delivery as long as they are unused and in original packaging. Damaged or defective items qualify for a full refund or free replacement."),
    (7, "refund_request", "My refund is taking longer than expected. Where is my money?",
     "Refunds take 5-7 business days to process after inspection, plus 2-3 days depending on your bank. If it has been more than 10 business days, share your order ID so we can trace the transaction."),
    (8, "refund_request", "I received a damaged or wrong item. Can I get a refund?",
     "Yes, we offer an instant full refund or free replacement for damaged or incorrect items. Upload a photo of the item under My Orders > Report Issue within 7 days of delivery."),

    # password_reset (9-12)
    (9, "password_reset", "I forgot my password. How do I reset it?",
     "Click 'Forgot Password' on the login page and enter your registered email address. We will send a password reset link that remains valid for 15 minutes."),
    (10, "password_reset", "I am not receiving the password reset email.",
     "Please check your spam or junk folder and verify you entered the email linked to your account. If it still does not arrive within 5 minutes, wait 2 minutes and request a new link."),
    (11, "password_reset", "My account is locked after too many failed login attempts.",
     "For security, accounts lock temporarily for 30 minutes after 5 failed login attempts. You can wait 30 minutes or use 'Forgot Password' to unlock your account immediately."),
    (12, "password_reset", "How do I change my current password or two-factor authentication?",
     "Log in and go to Account Settings > Security > Change Password. From the same page, you can also enable, update, or reset your two-factor authentication (2FA) method."),

    # billing_issue (13-16)
    (13, "billing_issue", "Why was I charged twice for the same order?",
     "A duplicate charge is often a temporary bank authorization hold that drops off automatically within 3-5 business days. If both charges settle on your statement, contact us with your order ID for an immediate refund."),
    (14, "billing_issue", "Where can I download my invoice or tax receipt?",
     "Go to My Orders > Order Details and click 'Download Invoice' to get a PDF copy with tax details. Invoices are generated automatically once payment is confirmed."),
    (15, "billing_issue", "My payment failed but money was deducted from my bank.",
     "Failed transactions where funds were debited are automatically reversed by your bank within 3-5 business days. Do not worry—if the order was not confirmed, you will not be billed permanently."),
    (16, "billing_issue", "Why does my bill have an unexpected fee or higher amount?",
     "Unexpected differences usually come from applicable taxes, shipping fees, or plan upgrades. Open Billing History in Account Settings to view an itemized breakdown of every charge."),

    # cancel_subscription (17-20)
    (17, "cancel_subscription", "How do I cancel my subscription?",
     "Go to Account Settings > Subscriptions > Manage Plan and click 'Cancel Subscription'. You will keep access until the end of your current billing cycle with no further charges."),
    (18, "cancel_subscription", "Will I be charged again if I cancel before the renewal date?",
     "No. Once you cancel, auto-renewal stops immediately and you will not be billed for the next cycle. Make sure to cancel at least 24 hours before your renewal date."),
    (19, "cancel_subscription", "Can I pause my subscription instead of cancelling?",
     "Yes, you can pause your subscription for up to 3 months under Account Settings > Subscriptions > Pause Plan. Billing resumes automatically when the pause period ends."),
    (20, "cancel_subscription", "I cancelled my subscription but was still charged.",
     "If you were billed after cancelling, it may be because the cancellation happened within 24 hours of renewal or on a second account. Share your subscription ID and we will verify and refund any erroneous charge."),

    # product_info (21-24)
    (21, "product_info", "What are the specifications, sizes, or compatibility of a product?",
     "Full technical specifications, dimensions, and compatibility details are listed under the 'Specifications' tab on each product page. You can also compare models side by side there."),
    (22, "product_info", "Does this product come with a warranty?",
     "All electronics and appliances include a standard 1-year manufacturer warranty covering hardware defects. Extended 2-year protection plans can be added at checkout."),
    (23, "product_info", "When will an out-of-stock item be restocked?",
     "Most popular items are restocked within 1-2 weeks. Click 'Notify Me' on the product page to receive an instant email alert as soon as it is back in stock."),
    (24, "product_info", "Are your products authentic and what is included in the box?",
     "Every item is 100% genuine and sourced directly from authorized brands. The 'In the Box' section on the product page lists all included accessories and cables."),

    # account_update (25-28)
    (25, "account_update", "How do I update my email address or phone number?",
     "Go to Account Settings > Profile > Contact Info to update your email address or phone number. You will be asked to verify the new contact via a one-time code."),
    (26, "account_update", "How do I add or remove a saved payment method?",
     "Open Account Settings > Payment Methods to add a new card, set a default method, or remove an expired card at any time."),
    (27, "account_update", "How do I update my saved shipping addresses?",
     "Visit Account Settings > Address Book to add a new delivery address, edit an existing one, or set your default shipping location."),
    (28, "account_update", "How do I delete my account permanently?",
     "Go to Account Settings > Privacy > Delete Account. Permanent deletion removes your profile and order history after a 14-day grace period, provided no active orders are open."),

    # other (29-32)
    (29, "other", "How can I contact a human support agent?",
     "You can reach our live support team Monday to Saturday, 9 AM to 8 PM via Live Chat in the Help Center, or reply to any ticket email to escalate to a specialist."),
    (30, "other", "Where can I share feedback or report a bug on the website?",
     "We appreciate your feedback! Use the 'Feedback' link in the website footer or email our support team with screenshots of any bug you encounter."),
    (31, "other", "Do you offer bulk discounts or corporate accounts?",
     "Yes, we offer volume pricing for businesses and educational institutions. Submit an inquiry through the Business Orders page and our sales team will respond within 1 business day."),
    (32, "other", "Where can I find your privacy policy and terms of service?",
     "Our Privacy Policy and Terms of Service are linked at the bottom of every page and inside Account Settings > Legal & Privacy."),
]


TEMPLATES = {
    "delivery_status": [
        "where is my order",
        "package still not here",
        "Where is my order? It was supposed to arrive {days} days ago.",
        "My package {order_id} has not been delivered yet.",
        "Tracking for order {order_id} has been stuck in transit since last week.",
        "It says delivered on the app but I never got my parcel.",
        "Can you check the delivery status of {order_id}?",
        "Courier hasn't updated my shipment location in {days} days.",
        "When will my order arrive? I need it urgently before Friday.",
        "Package delayed again, any update on when it actually ships?",
        "Can I change my delivery address for order {order_id}?",
        "My parcel was left somewhere else or lost in transit.",
        "I ordered this {days} days back and the courier tracking link just shows label created without any movement.",
        "The driver marked {order_id} as handed to resident while I was home all day and nobody rang the bell.",
        "Is my shipment stuck at customs or still sitting in your warehouse?",
        "Need an ETA on {order_id} because the estimated window passed yesterday.",
    ],
    "refund_request": [
        "want my money back",
        "refund for {order_id}",
        "I want a refund for my order {order_id}.",
        "The item I received is damaged, I want my money back.",
        "How do I return this product and get a full refund?",
        "I returned my item {days} days ago and still no refund in my bank.",
        "Wrong product was delivered, please initiate a refund.",
        "I am not satisfied with the quality and would like to return it.",
        "Where is my refund for order {order_id}? It has been over a week.",
        "Defective item arrived today, need a refund or replacement.",
        "Please process my return request for {order_id}.",
        "Is this item still eligible for the 30-day return refund?",
        "The box arrived crushed and the screen inside is cracked, how soon can you send a return label and credit my card?",
        "I sent the parcel back using your pickup service last Tuesday and tracking says you received it, so where is my money?",
        "Item doesn't match the photos at all, want to send it back.",
        "Can I get store credit or a direct bank refund for {order_id}?",
    ],
    "password_reset": [
        "cant login forgot password",
        "reset link not working",
        "I forgot my password and cannot log into my account.",
        "The password reset link is not arriving in my inbox.",
        "My account is locked after too many login attempts.",
        "Reset password link expired before I could click it.",
        "How do I change my password and update 2FA settings?",
        "Cannot sign in, it keeps saying invalid credentials.",
        "Please help me recover access to my account.",
        "Not getting the OTP or reset email for my login.",
        "I want to reset my password because I suspect unauthorized access.",
        "Two-factor authentication code is not working when I try to log in.",
        "Every time I enter the 6 digit code from my authenticator app it rejects it and locks me out for half an hour.",
        "I checked spam and promotions folders three times and your password recovery email still hasn't shown up.",
        "Locked out of my profile since morning, need a manual unlock.",
        "How do I disable old 2FA and set up a new login password?",
    ],
    "billing_issue": [
        "charged twice",
        "need my invoice",
        "Why was I charged twice for order {order_id}?",
        "I see an unknown charge of $49.99 on my credit card statement.",
        "My payment failed but the money was still deducted from my bank.",
        "Where can I download the PDF invoice for my last purchase?",
        "I was overcharged on my latest bill, please check the breakdown.",
        "Need a tax receipt with my company GST details for {order_id}.",
        "My promo code was applied but I got billed the full price.",
        "There is a duplicate transaction on my account from yesterday.",
        "Why is there an extra fee on my billing statement?",
        "Card declined error yet bank shows pending debit.",
        "My bank statement shows two identical debits from your store {days} days apart even though I only placed one order.",
        "Checkout froze during payment, threw an error, and my UPI account still got debited without generating an order number.",
        "Why did tax jump by 18% on my final receipt compared to cart?",
        "Looking for an itemized billing breakdown for last month.",
    ],
    "cancel_subscription": [
        "cancel my plan",
        "stop auto renew",
        "How do I cancel my monthly subscription?",
        "Please cancel my pro plan immediately before it renews.",
        "I do not want auto-renewal anymore, stop my membership.",
        "I cancelled my plan last week but got charged again today.",
        "Can I pause my subscription for two months instead of cancelling?",
        "Where is the cancel button for my recurring membership?",
        "Close my subscription and confirm I will not be billed next month.",
        "I no longer use the service, please terminate my subscription.",
        "Stop charging my card every month, I want out of this plan.",
        "How do I turn off auto-renew on my annual plan?",
        "I only signed up for a 7 day trial and don't want to roll into the paid tier, please end my membership now.",
        "Can I put my subscription on hold while I am traveling for a couple months instead of closing it completely?",
        "Tried clicking manage plan but the cancel option is greyed out.",
        "Confirm that my recurring plan won't renew tomorrow.",
    ],
    "product_info": [
        "product warranty?",
        "when restock",
        "Does this laptop come with a manufacturer warranty?",
        "What are the exact dimensions and weight of this product?",
        "Is this charger compatible with the 2025 model?",
        "When will the out-of-stock wireless headphones be restocked?",
        "What accessories are included inside the box?",
        "Is this product genuine and covered by a 1-year warranty?",
        "Can you tell me the battery life and specs of this item?",
        "Do you have this jacket available in size medium?",
        "What is the difference between the standard and pro versions?",
        "Is this item waterproof or suitable for outdoor use?",
        "Before I buy, can you confirm whether the USB-C cable and wall adapter are included in the box or sold separately?",
        "Looking at the specs tab I couldn't tell if this supports 220V power or only 110V, please clarify.",
        "Are your electronics sourced directly from authorized brands?",
        "How long does the standard manufacturer coverage last?",
    ],
    "account_update": [
        "update my email",
        "change shipping address",
        "How do I change the email address on my account?",
        "I got a new phone number and need to update my profile.",
        "Please help me update my saved shipping address.",
        "How do I remove an expired credit card from payment methods?",
        "I want to delete my account and all personal data permanently.",
        "Can I add a new default delivery address to my address book?",
        "My name is misspelled on my profile, how can I edit it?",
        "Need to update my billing card before the next order.",
        "How do I change my notification preferences in account settings?",
        "I want to link a new email to my existing profile.",
        "I moved to a new apartment last week and need to remove my old default street address and add the new one.",
        "My old debit card expired so please tell me where to add a new payment method and delete the old one.",
        "Want to close and erase my profile data permanently.",
        "Verification OTP isn't letting me swap my phone number in settings.",
    ],
    "other": [
        "talk to human",
        "website bug",
        "Can I speak to a human customer support agent please?",
        "Where can I report a bug I found on your checkout page?",
        "Do you offer bulk discounts for corporate or school orders?",
        "I just wanted to leave positive feedback for your support team.",
        "Where can I read your privacy policy and terms of service?",
        "Your website keeps crashing on Safari when I open my cart.",
        "Are you hiring or do you have a partner program?",
        "I have a general question that does not fit any category.",
        "How do I contact your press or media relations team?",
        "Just checking your customer service working hours.",
        "Our university lab wants to buy 40 units together, do you have an institutional or corporate discount program?",
        "Not really an order issue, just wanted to say your live chat helper yesterday was super patient and helpful.",
        "My booking was frozen earlier on the partner portal, who handles that?",
        "Looking for your terms of service and data privacy policy link.",
    ],
}

# Ambiguous / mixed-intent templates (~15% of dataset = ~180 tickets, ~22-23 per intent).
# Each mixes two intents or uses vague wording; labeled with its primary intent.
AMBIGUOUS_MIXED_TEMPLATES = {
    "delivery_status": [
        "My order {order_id} is {days} days late, should I wait or ask for a refund?",
        "Tracking says delivered to my old address, how do I update my address and get my parcel?",
        "Where is my package {order_id}? Also the box might be damaged when it arrives.",
        "I changed my shipping address in settings, will {order_id} go to the new one or is it delayed?",
        "Courier lost my item, do you resend it or refund my card automatically?",
        "Order {order_id} hasn't moved in {days} days, honestly thinking of cancelling my whole account.",
        "Did my replacement item ship yet or is it still out of stock?",
    ],
    "refund_request": [
        "My order {order_id} is {days} days late, forget it and just give me a refund.",
        "The delivered item is broken, can I return it and check if you have a replacement in stock?",
        "You charged me for a damaged product, I want my money back and an updated invoice.",
        "I returned the wrong size yesterday, when will the refund hit my card?",
        "Do you offer warranty replacement or only a refund if this stops working?",
        "Package arrived way too late so I don't need it anymore, how do I get refunded?",
        "I cancelled the order right after paying, why hasn't the money come back yet?",
    ],
    "password_reset": [
        "I forgot my password and also need to update my email address on my profile.",
        "Cannot login to cancel my subscription because the password reset email isn't coming.",
        "I updated my email but the password reset OTP still goes to the old phone number.",
        "Account locked after trying to sign in to download my invoice for {order_id}.",
        "Need to reset my login credentials so I can check where my delayed package is.",
        "Forgot password and lost access to my old email, can a human agent verify me?",
        "2FA keeps failing when I try to remove my expired credit card.",
    ],
    "billing_issue": [
        "I cancelled my plan yesterday so why was I billed again today?",
        "My payment failed but money was taken, should I reorder or wait for a refund?",
        "My invoice for {order_id} shows the wrong shipping address, can you fix the bill?",
        "I was charged for an out of stock item that never shipped.",
        "My promo code failed at checkout and now my card has a pending charge.",
        "Double charge on my card, please refund one and send me the corrected receipt.",
        "Why did my monthly bill go up? Also thinking of pausing my plan.",
    ],
    "cancel_subscription": [
        "You charged me twice this month, cancel my subscription right now!",
        "Stop billing my card every month and refund the last charge.",
        "Is the pro plan refundable if I cancel within {days} days?",
        "Please pause my membership until my delayed order {order_id} is resolved.",
        "I want to stop auto-renewal and also delete my saved payment card.",
        "Cancelled last week but still got billed, make sure my plan is actually closed.",
        "Can I downgrade or pause instead of cancelling before tomorrow's charge?",
    ],
    "product_info": [
        "Does this item have a warranty and what is the return window if it breaks?",
        "What is in the box? Half the accessories seem missing from my delivery {order_id}.",
        "The size is too small, can I check the dimensions of large and return this?",
        "Is the pro version covered by warranty or do I need a separate plan?",
        "When will this restock and will my pending order ship once it's back?",
        "Are bulk corporate orders eligible for the same 1-year warranty?",
        "Does this charger work with my older model or should I cancel the order?",
    ],
    "account_update": [
        "Please update my shipping address and tell me when my current order arrives.",
        "How do I edit my phone number if I forgot my login password?",
        "Remove my saved card and cancel any active auto-renewal on my account.",
        "Want to delete my account because my last order {order_id} was delayed by {days} days.",
        "Changed my email address, now where do my order invoices get sent?",
        "Need to update my billing card so my subscription doesn't fail.",
        "How do I update my name on the account for a tax invoice?",
    ],
    "other": [
        "Where do I report a bug when the cancel subscription button does not work?",
        "Can a human agent help me with a double charge on {order_id}?",
        "Just leaving feedback that your tracking page is confusing for delayed orders.",
        "Your checkout page crashed when I tried to update my payment method.",
        "Who do I email for corporate bulk pricing and GST invoices?",
        "Is there a live chat agent available to check my refund status?",
        "Privacy policy question: if I delete my account do you keep old billing records?",
    ],
}

POLITE_PREFIXES = ["Hi team, ", "Hello, ", "Good morning, ", "Excuse me, ", "Hi there, ", ""]
POLITE_SUFFIXES = [" Thank you so much!", " Please let me know, thanks.", " Appreciate your help!", " Thanks in advance.", ""]
ANGRY_PREFIXES = ["THIS IS RIDICULOUS!! ", "Worst service ever! ", "Seriously?! ", "I am so frustrated. ", "Unbelievable! "]
ANGRY_SUFFIXES = [" Fix this ASAP!!", " Losing my patience.", " Sort this out now!", " Waste of time!"]
RAMBLING_PREFIXES = [
    "So basically I was trying to sort this out earlier today and honestly ",
    "Hey, um, sorry to bother you guys again, literally just wanted to ask ",
    "Quick context, I have been a customer for a while now and anyway ",
]
FILLER_WORDS = ["um", "basically", "honestly", "like", "literally", "anyway"]

SLANG_REPLACEMENTS = [
    ("please", "pls"),
    ("Please", "Plz"),
    ("you", "u"),
    ("your", "ur"),
    ("thanks", "thx"),
    ("Thank you", "Thx"),
    ("cannot", "cant"),
    ("have not", "havent"),
    ("do not", "dont"),
    ("right now", "rn"),
    ("because", "cuz"),
]

TYPO_REPLACEMENTS = [
    ("order", "ordr"),
    ("refund", "refnd"),
    ("password", "pasword"),
    ("subscription", "subscrption"),
    ("delivered", "deliverd"),
    ("received", "recieved"),
    ("cancel", "cancell"),
    ("account", "acount"),
    ("charged", "chargd"),
    ("address", "adress"),
    ("invoice", "invocie"),
    ("warranty", "waranty"),
    ("payment", "paymnt"),
    ("package", "pakage"),
]

FAKE_NAMES = ["Rahul Sharma", "Priya Patel", "Sarah Jenkins", "Alex Rivera", "David Kim", "Ananya Rao"]
FAKE_EMAILS = ["rahul.s@example.com", "priya99@testmail.org", "sarah.j@demo.net", "alex.r@sample.io"]
FAKE_PHONES = ["9876543210", "+1-555-019-2834", "555-234-5678", "+91 9812345670"]


def _random_char_typo(word: str, rng: random.Random) -> str:
    if len(word) < 5 or not word.isalpha():
        return word
    idx = rng.randint(1, len(word) - 2)
    return word[:idx] + word[idx + 1] + word[idx] + word[idx + 2:]


def apply_variations(text: str, rng: random.Random) -> str:
    tone = rng.choices(
        ["neutral", "polite", "angry", "rambling", "slang", "typo"],
        weights=[0.20, 0.22, 0.18, 0.12, 0.14, 0.14],
    )[0]

    if tone == "polite":
        text = f"{rng.choice(POLITE_PREFIXES)}{text}{rng.choice(POLITE_SUFFIXES)}"
    elif tone == "angry":
        text = f"{rng.choice(ANGRY_PREFIXES)}{text}{rng.choice(ANGRY_SUFFIXES)}"
    elif tone == "rambling":
        text = f"{rng.choice(RAMBLING_PREFIXES)}{text[0].lower() + text[1:]}"
    elif tone == "slang":
        for src, dst in SLANG_REPLACEMENTS:
            if src in text and rng.random() < 0.7:
                text = text.replace(src, dst, 1)
    elif tone == "typo":
        replaced = False
        for src, dst in TYPO_REPLACEMENTS:
            if src in text and rng.random() < 0.7:
                text = text.replace(src, dst, 1)
                replaced = True
        if not replaced:
            words = text.split()
            if len(words) > 2:
                pos = rng.randrange(len(words))
                words[pos] = _random_char_typo(words[pos], rng)
                text = " ".join(words)

    # Occasional filler word (~15%)
    if rng.random() < 0.15:
        words = text.split()
        if len(words) >= 4:
            pos = rng.randint(1, len(words) - 2)
            words.insert(pos, rng.choice(FILLER_WORDS))
            text = " ".join(words)

    # Missing punctuation (~20%)
    if rng.random() < 0.20:
        text = text.replace("?", "").replace(".", "").replace(",", "").replace("!", "")

    # Mixed case noise (~18%)
    case_roll = rng.random()
    if case_roll < 0.10:
        text = text.lower()
    elif case_roll < 0.15:
        text = text.upper()
    elif case_roll < 0.18:
        words = text.split()
        text = " ".join(w.upper() if i % 3 == 0 else w.lower() for i, w in enumerate(words))

    # Synthetic PII (~15%)
    if rng.random() < 0.15:
        pii_type = rng.choice(["email", "phone", "name"])
        if pii_type == "email":
            text += f" My email is {rng.choice(FAKE_EMAILS)}."
        elif pii_type == "phone":
            text += f" Call me at {rng.choice(FAKE_PHONES)}."
        else:
            text = f"Hi, I am {rng.choice(FAKE_NAMES)}. " + text

    return " ".join(text.split())


def generate_datasets(seed: int = 42) -> None:
    cfg = load_config()
    rng = random.Random(seed)
    intents = cfg["intents"]

    tickets = []
    per_intent = 150
    ambiguous_per_intent = 23  # 23 * 8 = 184 (~15.3% of 1,200)

    for intent in intents:
        # 1. Ambiguous / mixed-intent tickets (~15%)
        amb_templates = AMBIGUOUS_MIXED_TEMPLATES[intent]
        for i in range(ambiguous_per_intent):
            tmpl = amb_templates[i % len(amb_templates)]
            order_id = f"#ORD-{rng.randint(10000, 99999)}"
            days = rng.randint(3, 14)
            text = apply_variations(tmpl.format(order_id=order_id, days=days), rng)
            tickets.append({"ticket_id": 0, "text": text, "intent": intent})

        # 2. Standard varied tickets
        std_templates = TEMPLATES[intent]
        for _ in range(per_intent - ambiguous_per_intent):
            tmpl = rng.choice(std_templates)
            order_id = f"#ORD-{rng.randint(10000, 99999)}"
            days = rng.randint(2, 15)
            text = apply_variations(tmpl.format(order_id=order_id, days=days), rng)
            tickets.append({"ticket_id": 0, "text": text, "intent": intent})

    rng.shuffle(tickets)
    for i, t in enumerate(tickets, start=1):
        t["ticket_id"] = i

    tickets_df = pd.DataFrame(tickets, columns=["ticket_id", "text", "intent"])
    tickets_path = ROOT_DIR / cfg["paths"]["tickets_csv"]
    tickets_path.parent.mkdir(parents=True, exist_ok=True)
    tickets_df.to_csv(tickets_path, index=False)

    faq_df = pd.DataFrame(FAQ_ENTRIES, columns=["faq_id", "intent", "question", "answer"])
    faq_path = ROOT_DIR / cfg["paths"]["faq_csv"]
    faq_df.to_csv(faq_path, index=False)

    print(f"Generated {len(tickets_df)} tickets ({ambiguous_per_intent * len(intents)} ambiguous/mixed = {ambiguous_per_intent * len(intents) / len(tickets_df):.1%}) -> {tickets_path}")
    print(tickets_df["intent"].value_counts().to_string())
    print(f"\nGenerated {len(faq_df)} FAQ entries -> {faq_path}")


if __name__ == "__main__":
    generate_datasets()
