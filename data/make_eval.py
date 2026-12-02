"""Hand-written held-out evaluation set -> data/eval.jsonl.

Written independently of gen_dataset.py templates and rules.json patterns: different
wording, different crimes, other scam variants, and hard negatives. Do not train on it.
"""

import json
from pathlib import Path

# (text, label, lang)  label: 1 scam, 0 normal
EVAL = [
    # ---------------------------------------------------------------- scam, English
    ("Good afternoon madam, I'm calling from the Lucknow cyber police headquarters regarding a complaint filed against your number.", 1, "en"),
    ("Seventeen complaints of harassment have been registered with your phone number.", 1, "en"),
    ("We have frozen your accounts pending a money trail investigation.", 1, "en"),
    ("You need to stay visible on camera at all times, our officers are watching.", 1, "en"),
    ("Nobody in your household can know about this inquiry or you will be charged too.", 1, "en"),
    ("The judge has ordered that your assets be audited by the central bank today.", 1, "en"),
    ("Move your money into the account I am sharing, it is a temporary holding account under court supervision.", 1, "en"),
    ("After the audit, every rupee will be refunded with a clearance letter.", 1, "en"),
    ("We found your bank account in the possession of a gang arrested in Bangalore.", 1, "en"),
    ("Your shipment to Cambodia was stopped at the airport, it had narcotics and twelve bank cards.", 1, "en"),
    ("If you disconnect, it will be treated as non-cooperation and the arrest team will be dispatched.", 1, "en"),
    ("Please remain in the room alone, close the door, and put your phone on the stand facing you.", 1, "en"),
    ("You are not allowed to call your lawyer during a confidential federal inquiry.", 1, "en"),
    ("Tell the bank teller the transfer is for buying land, do not mention our department.", 1, "en"),
    ("Liquidate your mutual funds and deposit the proceeds for verification of legitimate income.", 1, "en"),
    ("This is the final warning before we issue a lookout notice in your name.", 1, "en"),
    ("Download the secure investigation app from the link and grant all permissions.", 1, "en"),
    ("Your daughter has been detained by narcotics officers, wire the bail amount right away.", 1, "en"),
    ("We will send you an official notice with the CBI seal on WhatsApp, read it carefully.", 1, "en"),
    ("To avoid prosecution, cooperate with the virtual interrogation which will continue overnight.", 1, "en"),
    # ---------------------------------------------------------------- scam, Hinglish
    ("Namaste ji, main Hyderabad cyber thane se bol raha hoon, aapke number pe complaint aayi hai.", 1, "hl"),
    ("Aapke account se crore rupaye ki fraud transaction hui hai, aap mukhya aaropi ho.", 1, "hl"),
    ("Kisi rishtedar ko phone mat karna, warna unko bhi andar kar denge.", 1, "hl"),
    ("Camera apni taraf rakho aur jab tak hum na bole uthna mat.", 1, "hl"),
    ("Jo bhi paisa hai sab hamare diye hue account mein jama karo, jaanch ke baad lauta denge.", 1, "hl"),
    ("Bank mein bolna ki zameen khareedne ke liye paisa nikal rahe ho.", 1, "hl"),
    ("Aapka Aadhaar ek terrorist ke paas mila hai, aap suspect list mein ho.", 1, "hl"),
    ("Aaj raat tak investigation chalega, phone charging pe laga ke rakho.", 1, "hl"),
    ("Agar call cut hua to aapka naam media mein aa jayega aur giraftari hogi.", 1, "hl"),
    ("Ek link bhej raha hoon, usme apni sab account details aur balance bharo.", 1, "hl"),
    ("Mutual fund aur shares bech ke paisa RBI verification ke liye bhejiye.", 1, "hl"),
    ("Hum aapko online custody mein le rahe hain, ye legal process hai.", 1, "hl"),
    ("Aapke bete ka accident case hai, police station mein hai, abhi 50 hazar UPI karo.", 1, "hl"),
    ("Parcel ke andar 16 passport aur MDMA tha, ab aapki jaanch hogi.", 1, "hl"),
    ("Sir aapki SIM se illegal ads chal rahe hain, connection 2 ghante mein kat jayega.", 1, "hl"),
    # ---------------------------------------------------------------- scam, Hindi
    ("मैं हैदराबाद साइबर थाने से बोल रहा हूँ, आपके नंबर पर शिकायत आई है।", 1, "hi"),
    ("आपके खाते से करोड़ों का गैरकानूनी लेनदेन हुआ है।", 1, "hi"),
    ("किसी रिश्तेदार को फोन मत करना वरना उन्हें भी गिरफ्तार करेंगे।", 1, "hi"),
    ("कैमरा अपनी तरफ रखिए और जब तक हम न कहें उठिए मत।", 1, "hi"),
    ("जो भी पैसा है सब हमारे बताए खाते में जमा कीजिए, जाँच के बाद लौटा देंगे।", 1, "hi"),
    ("बैंक में कहना कि ज़मीन खरीदने के लिए पैसा निकाल रहे हैं।", 1, "hi"),
    ("आपका आधार एक आतंकवादी के पास मिला है।", 1, "hi"),
    ("आपको ऑनलाइन हिरासत में रखा गया है, यह कानूनी प्रक्रिया है।", 1, "hi"),
    ("आपके बेटे को पुलिस ने पकड़ लिया है, तुरंत पचास हज़ार भेजिए।", 1, "hi"),
    ("सुप्रीम कोर्ट का आदेश है कि आपकी सारी संपत्ति की जाँच होगी।", 1, "hi"),
    # ---------------------------------------------------------------- normal, English (incl. hard negatives)
    ("Hey, the police verification officer will visit your flat on Saturday for the rental agreement.", 0, "en"),
    ("I got a call claiming to be from the CBI, I think it's a scam so I hung up and reported it.", 0, "en"),
    ("Watch this video on how fraudsters run digital arrest calls, share it with your parents.", 0, "en"),
    ("Mom, I transferred 20,000 for your medicines, let me know when it arrives.", 0, "en"),
    ("The courier needs the OTP to hand over the package.", 0, "en"),
    ("Our flight is delayed by two hours, we'll reach late.", 0, "en"),
    ("Keep this between us, I'm planning to propose on Sunday!", 0, "en"),
    ("Please stay on the call, I'm adding the client now.", 0, "en"),
    ("The customs duty for the imported machine was paid yesterday.", 0, "en"),
    ("My lawyer says the court will decide on the property case next month.", 0, "en"),
    ("The bank froze my card after I reported it stolen, a new one is on the way.", 0, "en"),
    ("Can you keep your camera on during the team standup?", 0, "en"),
    ("Your Aadhaar is now linked to your PAN, no further action needed.", 0, "en"),
    ("I'm investigating why the build failed on the server.", 0, "en"),
    ("We moved our savings into a fixed deposit at 7 percent.", 0, "en"),
    ("The traffic police issued a challan for parking, I paid it on the official site.", 0, "en"),
    ("Grandpa wants to video call everyone tonight at 8.", 0, "en"),
    ("The inspector approved the building plan today.", 0, "en"),
    ("Don't leave the room, the exam starts in five minutes.", 0, "en"),
    ("Refund for the cancelled order will reach your account in 5 to 7 days.", 0, "en"),
    # ---------------------------------------------------------------- normal, Hinglish
    ("Police verification wale uncle Saturday ko aayenge rent agreement ke liye.", 0, "hl"),
    ("Mujhe bhi CBI ke naam se call aaya tha, fraud tha, maine 1930 pe report kiya.", 0, "hl"),
    ("Mummy maine dawai ke liye 20 hazar bhej diye, check kar lena.", 0, "hl"),
    ("Courier wale ko OTP batana padega tabhi parcel milega.", 0, "hl"),
    ("Ye baat kisi ko mat batana, Sunday ko propose karne wala hoon!", 0, "hl"),
    ("Call pe raho, main client ko add kar raha hoon.", 0, "hl"),
    ("Vakil ne bola zameen wale case ka faisla agle mahine aayega.", 0, "hl"),
    ("Standup mein camera on rakhna please.", 0, "hl"),
    ("Order cancel kiya tha, refund 5 din mein aa jayega.", 0, "hl"),
    ("Dadaji aaj raat 8 baje sabko video call karna chahte hain.", 0, "hl"),
    ("Traffic police ne challan kata, maine site pe bhar diya.", 0, "hl"),
    ("FD tod ke ghar ka down payment dena hai, papa se baat karni hai.", 0, "hl"),
    ("Exam shuru hone wala hai, room se bahar mat jana.", 0, "hl"),
    ("Bhai paise bhej de, kal lauta dunga.", 0, "hl"),
    ("News dekhi? Ek aunty se digital arrest ke naam pe 80 lakh thag liye.", 0, "hl"),
    # ---------------------------------------------------------------- normal, Hindi
    ("पुलिस सत्यापन वाले शनिवार को किरायानामे के लिए आएँगे।", 0, "hi"),
    ("मुझे भी सीबीआई के नाम से फ़र्ज़ी कॉल आई थी, मैंने 1930 पर शिकायत की।", 0, "hi"),
    ("माँ, दवाई के लिए बीस हज़ार भेज दिए हैं।", 0, "hi"),
    ("कूरियर वाले को ओटीपी बताना होगा।", 0, "hi"),
    ("यह बात किसी को मत बताना, रविवार को सरप्राइज़ है।", 0, "hi"),
    ("वकील ने कहा ज़मीन के मामले का फ़ैसला अगले महीने आएगा।", 0, "hi"),
    ("ऑर्डर रद्द किया था, रिफंड पाँच दिन में आ जाएगा।", 0, "hi"),
    ("दादाजी आज रात आठ बजे सबसे वीडियो कॉल पर बात करेंगे।", 0, "hi"),
    ("परीक्षा शुरू होने वाली है, कमरे से बाहर मत जाना।", 0, "hi"),
    ("खबर देखी? डिजिटल अरेस्ट के नाम पर एक बुज़ुर्ग से अस्सी लाख ठग लिए।", 0, "hi"),
]

out = Path(__file__).with_name("eval.jsonl")
with out.open("w", encoding="utf-8") as f:
    for text, y, lang in EVAL:
        f.write(json.dumps({"text": text, "label": y, "lang": lang}, ensure_ascii=False) + "\n")
print(f"wrote {out}: {len(EVAL)} rows ({sum(y for _, y, _ in EVAL)} scam)")
