"""Synthetic dataset generator for Support Desk Agent.

Generates:
1. data/tickets.csv (~1,200 synthetic customer support tickets across 8 intents)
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
        "Where is my order? It was supposed to arrive {days} days ago.",
        "My package {order_id} has not been delivered yet.",
        "Tracking for order {order_id} has been stuck in transit since last week.",
        "It says delivered on the app but I never got my parcel.",
        "Can you check the delivery status of {order_id}?",
        "Courier hasn't updated my shipment location in 3 days.",
        "When will my order arrive? I need it urgently.",
        "Package delayed again, any update on when it ships?",
        "Can I change my delivery address for order {order_id}?",
        "My parcel was left somewhere else or lost in transit.",
    ],
    "refund_request": [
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
    ],
    "password_reset": [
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
    ],
    "billing_issue": [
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
    ],
    "cancel_subscription": [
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
    ],
    "product_info": [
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
    ],
    "account_update": [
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
    ],
    "other": [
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
    ],
}

MIXED_INTENT_EXAMPLES = [
    ("My order {order_id} is 10 days late, forget it and just give me a refund.", "refund_request"),
    ("You charged me twice this month, cancel my subscription right now!", "cancel_subscription"),
    ("I forgot my password and also need to update my email address.", "password_reset"),
    ("I cancelled my plan yesterday so why was I billed again today?", "billing_issue"),
    ("The delivered item is broken, can I return it and check if you have a replacement in stock?", "refund_request"),
    ("Where is my package {order_id} and can I change the delivery address?", "delivery_status"),
    ("My payment failed but money was taken, should I reorder or get a refund?", "billing_issue"),
    ("Cannot login to cancel my subscription because the reset email isn't coming.", "password_reset"),
    ("Does this item have a warranty and what is the return window if it breaks?", "product_info"),
    ("Please update my shipping address and tell me when my current order arrives.", "account_update"),
    ("I never got my parcel {order_id} so I want my money back.", "delivery_status"),
    ("Stop billing my card every month and refund the last charge.", "cancel_subscription"),
    ("How do I edit my phone number if I forgot my login password?", "account_update"),
    ("Is the pro plan refundable if I cancel within 7 days?", "cancel_subscription"),
    ("My invoice shows the wrong shipping address, can I update it?", "billing_issue"),
    ("The size is too small, can I check the dimensions of large and return this?", "product_info"),
    ("Account locked after changing my email, please send a reset link.", "password_reset"),
    ("Tracking says delivered but nothing is here, do I get a refund?", "delivery_status"),
    ("I was charged for an out of stock item that never shipped.", "billing_issue"),
    ("Want to delete my account because my last order was delayed by 2 weeks.", "account_update"),
    ("Where do I report a bug when the cancel button does not work?", "other"),
    ("Can a human agent help me with a double charge on {order_id}?", "other"),
    ("Do you offer warranty replacement or only a refund for defective electronics?", "product_info"),
    ("My promo code failed at checkout and now my card has a pending charge.", "billing_issue"),
    ("Please pause my membership until my delayed order {order_id} is resolved.", "cancel_subscription"),
    ("I updated my email but the password reset OTP still goes to the old one.", "password_reset"),
    ("What is in the box? Half the accessories seem missing from my delivery.", "product_info"),
    ("Remove my saved card and cancel any active auto-renewal.", "account_update"),
    ("I returned the wrong size yesterday, when will the replacement ship?", "refund_request"),
    ("Just leaving feedback that your tracking page is confusing.", "other"),
]

POLITE_PREFIXES = [
    "Hi team, ",
    "Hello, ",
    "Good morning, could you please help? ",
    "Excuse me, ",
    "Hi there, hope you are doing well. ",
    "",
]

POLITE_SUFFIXES = [
    " Thank you so much!",
    " Please let me know, thanks.",
    " Appreciate your help!",
    " Thanks in advance.",
    "",
]

ANGRY_PREFIXES = [
    "THIS IS RIDICULOUS!! ",
    "Worst service ever! ",
    "Seriously?! ",
    "I am so frustrated right now. ",
    "Unbelievable! ",
]

ANGRY_SUFFIXES = [
    " Fix this ASAP!!",
    " I am losing my patience.",
    " Sort this out immediately!",
    " Waste of time and money!",
]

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
]

FAKE_NAMES = ["Rahul Sharma", "Priya Patel", "Sarah Jenkins", "Alex Rivera", "David Kim", "Ananya Rao"]
FAKE_EMAILS = ["rahul.s@example.com", "priya99@testmail.org", "sarah.j@demo.net", "alex.r@sample.io"]
FAKE_PHONES = ["9876543210", "+1-555-019-2834", "555-234-5678", "+91 9812345670"]


def apply_variations(text: str, rng: random.Random) -> str:
    style = rng.choices(["neutral", "polite", "angry", "slang", "typo"], weights=[0.25, 0.25, 0.20, 0.15, 0.15])[0]

    if style == "polite":
        text = f"{rng.choice(POLITE_PREFIXES)}{text}{rng.choice(POLITE_SUFFIXES)}"
    elif style == "angry":
        text = f"{rng.choice(ANGRY_PREFIXES)}{text}{rng.choice(ANGRY_SUFFIXES)}"
    elif style == "slang":
        for src, dst in SLANG_REPLACEMENTS:
            if src in text and rng.random() < 0.7:
                text = text.replace(src, dst, 1)
    elif style == "typo":
        for src, dst in TYPO_REPLACEMENTS:
            if src in text and rng.random() < 0.7:
                text = text.replace(src, dst, 1)

    # Optionally inject synthetic PII (~15% of tickets)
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
    ticket_id = 1
    per_intent = 150

    # Reserve 30 distinct mixed-intent tickets distributed across intents
    for tmpl, intent in MIXED_INTENT_EXAMPLES:
        order_id = f"#ORD-{rng.randint(10000, 99999)}"
        text = tmpl.format(order_id=order_id)
        text = apply_variations(text, rng)
        tickets.append({"ticket_id": ticket_id, "text": text, "intent": intent})
        ticket_id += 1

    # Count how many already added per intent
    counts = {intent: sum(1 for t in tickets if t["intent"] == intent) for intent in intents}

    for intent in intents:
        needed = per_intent - counts[intent]
        templates = TEMPLATES[intent]
        for _ in range(needed):
            tmpl = rng.choice(templates)
            order_id = f"#ORD-{rng.randint(10000, 99999)}"
            days = rng.randint(3, 14)
            text = tmpl.format(order_id=order_id, days=days)
            text = apply_variations(text, rng)
            tickets.append({"ticket_id": ticket_id, "text": text, "intent": intent})
            ticket_id += 1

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

    print(f"Generated {len(tickets_df)} tickets -> {tickets_path}")
    print(tickets_df["intent"].value_counts().to_string())
    print(f"\nGenerated {len(faq_df)} FAQ entries -> {faq_path}")


if __name__ == "__main__":
    generate_datasets()
