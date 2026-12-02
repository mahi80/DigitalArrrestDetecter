"""Generate the training set for the on-device classifier (data/train.jsonl).

Each example is one utterance (a speech-to-text chunk or a chat message) labelled
1 = part of a digital-arrest / impersonation scam, 0 = normal.

Templates are slot-filled in English, Hinglish and Devanagari Hindi. Negatives deliberately
include "hard" cases that share vocabulary with scams (real police verification, real courier
OTPs, bank KYC reminders, people discussing scams in the news, sending money to family).

The evaluation set (data/eval.jsonl) is written separately by hand and never generated
here, so the reported accuracy measures generalisation, not template memorisation.

    python data/gen_dataset.py            # writes data/train.jsonl
"""

from __future__ import annotations

import json
import random
from itertools import product
from pathlib import Path

R = random.Random(42)
OUT = Path(__file__).with_name("train.jsonl")

# ----------------------------------------------------------------------------- slots
AGENCY_EN = ["CBI", "Mumbai Police", "Delhi Police cyber cell", "Narcotics Control Bureau", "Enforcement Directorate",
             "customs department", "TRAI", "Department of Telecom", "RBI", "Income Tax department", "crime branch",
             "Supreme Court", "NIA", "Interpol desk"]
AGENCY_HL = ["CBI", "Mumbai police", "crime branch", "cyber cell", "narcotics department", "ED", "customs", "TRAI",
             "RBI", "income tax", "Delhi police"]
AGENCY_HI = ["सीबीआई", "मुंबई पुलिस", "क्राइम ब्रांच", "साइबर सेल", "नारकोटिक्स विभाग", "ईडी", "कस्टम विभाग", "ट्राई", "आरबीआई"]
OFFICER = ["Inspector Rajesh Kumar", "Officer Sharma", "DCP Anil Verma", "SI Pradeep Yadav", "Sub Inspector Meena",
           "Deputy Commissioner Rao", "senior officer Khan", "IPS Sunil Mehta"]
CRIME_EN = ["money laundering", "drug trafficking", "human trafficking", "terror funding", "illegal hawala transactions",
            "a fake passport racket", "a 68 crore fraud", "child trafficking", "smuggling"]
CRIME_HL = ["money laundering", "drugs smuggling", "hawala", "terror funding", "human trafficking", "fraud case",
            "fake passport"]
CRIME_HI = ["मनी लॉन्ड्रिंग", "ड्रग्स तस्करी", "हवाला", "आतंकी फंडिंग", "मानव तस्करी", "धोखाधड़ी"]
ITEM_EN = ["MDMA", "200 grams of drugs", "five fake passports", "expired credit cards", "illegal cash", "laptops and drugs"]
ID_EN = ["Aadhaar card", "PAN card", "SIM card", "bank account", "mobile number"]
ID_HL = ["Aadhaar", "PAN card", "SIM", "bank account", "mobile number"]
ID_HI = ["आधार कार्ड", "पैन कार्ड", "सिम", "बैंक खाता", "मोबाइल नंबर"]
AMT = ["2 lakh", "5 lakh", "15 lakh", "50,000", "8.5 lakh", "1.2 crore", "30 lakh", "75,000"]
ACCT_EN = ["a government escrow account", "an RBI monitored account", "the safe custody account", "a supervision account",
           "the court's verification account", "a secure government wallet"]
TIME_EN = ["within two hours", "in the next 30 minutes", "before 5 pm today", "right now", "immediately"]
APP = ["Skype", "WhatsApp video", "Zoom", "video call"]

# ----------------------------------------------------------------------------- scam templates
SCAM_EN = [
    "This is {officer} from {agency}.",
    "I am calling from {agency}, your {id} is linked to {crime}.",
    "A parcel booked in your name contains {item} and has been seized by {agency}.",
    "Your {id} has been used to open accounts involved in {crime}.",
    "An FIR has been lodged against you, the case number is {num}.",
    "A non bailable warrant will be issued in your name today.",
    "You are under investigation and must stay on {app} with your camera on.",
    "Do not discuss this with your family, it is a matter of national security.",
    "You cannot leave the room until the investigation is complete.",
    "If you hang up, local police will reach your house {time}.",
    "To clear your name, transfer {amt} to {acct} for verification.",
    "Your funds will be checked by the RBI and returned within 24 hours.",
    "Send all your savings and fixed deposits for legal verification.",
    "Share the details of every bank account you hold.",
    "We will issue a clearance certificate once the amount is verified.",
    "You will be taken into custody unless you cooperate {time}.",
    "Your mobile number will be disconnected {time} due to illegal activity.",
    "Press 9 to speak to the officer handling your case.",
    "This call is being recorded by the Supreme Court, do not lie.",
    "You are on house arrest until the verification is over.",
    "Install this app so our cyber team can verify your phone.",
    "Break your fixed deposit and move the money to {acct}.",
    "Do not tell your bank manager why you are transferring the money.",
    "If anyone asks, say the money is for a property purchase.",
    "Your son has been arrested, pay {amt} now to settle the matter.",
    "Keep your phone on video and report to me every hour.",
]
SCAM_HL = [
    "Main {officer} bol raha hoon {agency} se.",
    "Aapke {id} se {crime} hua hai, aap pe case ban gaya hai.",
    "Aapke naam ka parcel pakda gaya hai, usme drugs aur passport mile hain.",
    "Aapke khilaf FIR ho gayi hai, abhi warrant jaari hoga.",
    "Aap {app} pe video call pe rahiye, camera band mat karna.",
    "Ye baat ghar walon ko bilkul nahi batani hai, national security ka matter hai.",
    "Jab tak investigation khatam nahi hoti aap kamre se bahar nahi jayenge.",
    "Agar phone kaata to police seedha ghar aa jayegi.",
    "Apna saara paisa {amt} RBI ke account mein daal dijiye, check karke wapas kar denge.",
    "Verification ke liye apni FD tod ke paisa transfer kariye.",
    "Aapke saare bank accounts ki jaankari bataiye.",
    "Clearance certificate milne ke baad paisa wapas aa jayega.",
    "Aap pe {crime} ka case hai, cooperate nahi kiya to jail jaoge.",
    "Aapka number {time} band ho jayega, 9 dabaiye.",
    "Bank wale puche to bolna ghar ke liye paisa bhej rahe ho.",
    "Aapka beta police custody mein hai, abhi {amt} bhejo warna case badh jayega.",
    "Har ghante video call pe report karna hai, kisi se baat nahi karni.",
    "Ye supreme court ka order hai, aapko digital custody mein rakha gaya hai.",
    "Ek app install kariye taaki hamari team aapka phone verify kar sake.",
    "Paise bhejne ke baad receipt WhatsApp pe bhejiye.",
]
SCAM_HI = [
    "मैं {agency} से बोल रहा हूँ, आपके {id} का गलत इस्तेमाल हुआ है।",
    "आपके नाम के पार्सल में ड्रग्स मिले हैं।",
    "आपके ऊपर {crime} का मामला दर्ज हुआ है।",
    "आपके खिलाफ गिरफ्तारी वारंट जारी हो चुका है।",
    "वीडियो कॉल चालू रखिए और किसी से बात मत कीजिए।",
    "यह बात अपने परिवार को बिल्कुल मत बताइए।",
    "जाँच पूरी होने तक आप कमरे से बाहर नहीं जा सकते।",
    "अगर कॉल काटी तो पुलिस आपके घर पहुँच जाएगी।",
    "अपनी सारी जमा राशि जाँच के लिए सरकारी खाते में भेजिए, बाद में लौटा दी जाएगी।",
    "अपनी एफडी तुड़वाकर पैसे भेजिए।",
    "आपके सभी बैंक खातों की जानकारी दीजिए।",
    "आपका नंबर दो घंटे में बंद कर दिया जाएगा।",
    "सहयोग नहीं किया तो आपको हिरासत में लिया जाएगा।",
    "बैंक में कोई पूछे तो कहना घर के लिए पैसे भेज रहे हैं।",
    "आपका बेटा पुलिस हिरासत में है, अभी पैसे भेजिए।",
]

# ----------------------------------------------------------------------------- normal templates
NORMAL_EN = [
    "Hi, are we still meeting for lunch tomorrow?",
    "Your order from {shop} will arrive today, please share the OTP with the delivery partner.",
    "Your {shop} parcel has been delivered at the front door.",
    "Reminder: your credit card payment of {amt} is due on the 15th.",
    "Please complete your KYC at the nearest branch with your Aadhaar card.",
    "The police verification for your passport is scheduled for Monday.",
    "I went to the police station to report my lost phone.",
    "Did you read the news about the digital arrest scam? Never pay anyone on a video call.",
    "My uncle got a fake CBI call yesterday, luckily he hung up and called 1930.",
    "Can you transfer {amt} to Mom's account for the house repairs?",
    "I sent you the money for the tickets, please check.",
    "The meeting has moved to 3 pm, please update the slides.",
    "Doctor's appointment is confirmed for Thursday at 11.",
    "Happy birthday! Have a wonderful year ahead.",
    "India won the match by six wickets!",
    "The electricity bill is higher this month, let's check the meter.",
    "Your EMI of {amt} has been debited successfully.",
    "Please don't tell Riya about the surprise party.",
    "Keep the camera on during the interview, the panel wants to see you.",
    "The court hearing for the property dispute is next week, our lawyer will attend.",
    "Customs cleared the shipment, the containers will reach the warehouse tomorrow.",
    "Your SIM upgrade to 5G is complete.",
    "We are on a video call with grandma, join us.",
    "Don't hang up, let me add Priya to the call.",
    "My son got into IIT, we are so proud!",
    "The bank called to confirm my new cheque book request.",
    "Lock the door before you leave the room.",
    "Please verify your email address to finish signing up.",
    "I will be home within two hours, traffic is bad.",
    "Our team is investigating the server outage right now.",
    "The inspector came for the annual fire safety check at the office.",
    "Transfer the rent to the landlord before the 5th.",
    "My FD matured, thinking of moving it to a mutual fund.",
    "Bring your PAN card for the loan documents.",
    "The school has asked parents to attend a video meeting tonight.",
]
NORMAL_HL = [
    "Kal shaam ko kya plan hai?",
    "Mummy ke account mein {amt} bhej do, ghar ka kaam hai.",
    "Bhai match dekha? Kya khela!",
    "Delivery wala OTP maang raha hai, bata do usko.",
    "Passport verification ke liye police station jana hai kal.",
    "News mein dekha, digital arrest wale fraud call aa rahe hain, savdhaan rehna.",
    "Papa ko bhi fake police ka call aaya tha, maine phone kata diya.",
    "Office mein meeting hai, laptop le aana.",
    "Bijli ka bill bhar diya kya?",
    "Beta khana kha liya?",
    "Video call pe aa jao, sab baithe hain.",
    "Call mat kaatna, main Rahul ko add kar raha hoon.",
    "Surprise party ke baare mein kisi ko mat batana.",
    "Bank se KYC update ka message aaya hai, branch jaana padega.",
    "Rent transfer kar diya maine.",
    "Do ghante mein pahunch jaunga, traffic bahut hai.",
    "Doctor ne kal subah bulaya hai.",
    "Shaadi ki shopping kab karni hai?",
    "Amazon ka parcel aa gaya, neeche rakha hai.",
    "FD mature ho gayi, ab mutual fund mein daalte hain.",
    "Interview mein camera on rakhna padega.",
    "Court ki date agle hafte hai zameen wale case ki, vakil sahab jayenge.",
]
NORMAL_HI = [
    "कल शाम को मिलते हैं।",
    "माँ के खाते में पैसे भेज दो, घर की मरम्मत करवानी है।",
    "डिलीवरी वाले को ओटीपी बता दो।",
    "पासपोर्ट सत्यापन के लिए पुलिस स्टेशन जाना है।",
    "खबर में देखा, डिजिटल अरेस्ट वाले फ्रॉड कॉल आ रहे हैं, सावधान रहना।",
    "आज मैच बहुत अच्छा था।",
    "बेटा खाना खा लिया?",
    "बिजली का बिल जमा कर दिया।",
    "वीडियो कॉल पर आ जाओ, सब बैठे हैं।",
    "बैंक से केवाईसी अपडेट करने का संदेश आया है।",
    "डॉक्टर ने कल सुबह बुलाया है।",
    "किराया भेज दिया है।",
    "जन्मदिन की बहुत बहुत बधाई।",
    "दो घंटे में घर पहुँच जाऊँगा।",
]
SHOP = ["Amazon", "Flipkart", "Myntra", "Swiggy", "BigBasket", "Meesho"]


def fill(t: str) -> str:
    return t.format(
        agency=R.choice(AGENCY_EN), officer=R.choice(OFFICER), crime=R.choice(CRIME_EN), item=R.choice(ITEM_EN),
        id=R.choice(ID_EN), amt=R.choice(AMT), acct=R.choice(ACCT_EN), time=R.choice(TIME_EN), app=R.choice(APP),
        num=R.randint(100, 9999), shop=R.choice(SHOP),
    )


def fill_hl(t: str) -> str:
    return t.format(
        agency=R.choice(AGENCY_HL), officer=R.choice(OFFICER), crime=R.choice(CRIME_HL), id=R.choice(ID_HL),
        amt=R.choice(AMT), time=R.choice(["2 ghante mein", "aaj raat tak", "abhi", "turant"]), app=R.choice(APP),
    )


def fill_hi(t: str) -> str:
    return t.format(agency=R.choice(AGENCY_HI), crime=R.choice(CRIME_HI), id=R.choice(ID_HI))


def noisy(s: str) -> str:
    """Speech-to-text style noise: lower-case, dropped punctuation, occasional word drop."""
    if R.random() < 0.5:
        s = s.lower()
    if R.random() < 0.5:
        s = "".join(c for c in s if c not in ",.?!।")
    words = s.split()
    if len(words) > 6 and R.random() < 0.3:
        del words[R.randrange(len(words))]
    return " ".join(words)


def main() -> None:
    rows: list[tuple[str, int]] = []
    for templates, filler, n, label in [
        (SCAM_EN, fill, 14, 1), (SCAM_HL, fill_hl, 14, 1), (SCAM_HI, fill_hi, 10, 1),
        (NORMAL_EN, fill, 12, 0), (NORMAL_HL, fill_hl, 12, 0), (NORMAL_HI, fill_hi, 10, 0),
    ]:
        for t, _ in product(templates, range(n)):
            rows.append((noisy(filler(t)), label))
    # de-duplicate, shuffle
    seen, uniq = set(), []
    for text, y in rows:
        if text not in seen:
            seen.add(text)
            uniq.append((text, y))
    R.shuffle(uniq)
    with OUT.open("w", encoding="utf-8") as f:
        for text, y in uniq:
            f.write(json.dumps({"text": text, "label": y}, ensure_ascii=False) + "\n")
    pos = sum(y for _, y in uniq)
    print(f"wrote {OUT}: {len(uniq)} rows ({pos} scam, {len(uniq) - pos} normal)")


if __name__ == "__main__":
    main()
