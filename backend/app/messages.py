"""Everything the agent says, in English and Hindi."""

SLOT_NAMES = {
    "en": {"09-11": "9 to 11 in the morning", "11-13": "11 to 1", "14-16": "2 to 4 in the afternoon",
           "16-18": "4 to 6 in the evening"},
    "hi": {"09-11": "सुबह 9 से 11", "11-13": "11 से 1", "14-16": "दोपहर 2 से 4", "16-18": "शाम 4 से 6"},
}

APPLIANCES_HI = {
    "Washing machine": "वॉशिंग मशीन", "Refrigerator": "फ्रिज", "Water purifier": "वॉटर प्यूरीफायर",
    "Air conditioner": "एसी", "Microwave": "माइक्रोवेव", "Geyser": "गीज़र", "Dishwasher": "डिशवॉशर",
    "Television": "टीवी", "Mixer grinder": "मिक्सर ग्राइंडर", "Chimney": "चिमनी",
}

TEXT = {
    "en": {
        "intro": "Hello {name}. This is an automated call from VisitSure, your appliance repair service. "
                 "Your {appliance} visit is tomorrow, {slot}.",
        "intro_waiting": "Hello {name}. This is an automated call from VisitSure, your appliance repair service. "
                         "A place has opened tomorrow, {slot}, for your {appliance}.",
        "menu": "Press 1 to confirm tomorrow's visit, 2 to cancel, 3 to reschedule.",
        "wrong_key": "Sorry, {key} is not an option.",
        "confirmed": "Thank you. Your visit is confirmed for tomorrow, {slot}.",
        "cancelled": "Your visit is cancelled. Thank you for telling us. Goodbye.",
        "keep_until_new": "Sure, let us find another time. We will keep your present slot until a new one is booked.",
        "ask_problem": "What is the problem with the appliance?",
        "ask_landmark": "What is a landmark near your address?",
        "ask_time_ok": "Tell us too if you prefer a different time.",
        "offer": "The free slots tomorrow are: {slots}. Which one would you like?",
        "offer_one": "The only other free slot tomorrow is {slots}. Does that work for you?",
        "slot_full": "Sorry, {slot} is full.",
        "not_home": "No problem. We will find another time.",
        "need_exact": "I need one exact slot so the technician comes at the right time.",
        "booked": "Done. Your visit is booked for tomorrow, {slot}.",
        "complete": "Thank you. The technician will come tomorrow, {slot}. Goodbye.",
        "not_understood": "Sorry, I did not get everything.",
        "danger": "Please stop using the appliance now. Only if it is safe, switch it off at the mains. "
                  "Stay away if you see smoke or fire. A person from our team will handle this as urgent.",
        "gas": "Please stop using the appliance. Do not touch any switches or light a flame. Open the windows "
               "and go outside. A person from our team will handle this as urgent.",
        "opt_out": "Sorry for the trouble. We will not call you again. Goodbye.",
        "handoff": "I will pass this to a person on our team, who will help you. Goodbye.",
        "faq_unknown": "I do not have that information, so I am passing your question to a person on our team.",
        "from_price_list": "According to our price list:",
        "faq_human": "A person on our team will follow up on this.",
        "no_answer": "(No answer. We will try again.)",
        "gave_up": "(No answer. A person will decide what to do with the visit.)",
    },
    "hi": {
        "intro": "नमस्ते {name} जी। यह VisitSure रिपेयर सर्विस की ओर से एक ऑटोमेटेड कॉल है। "
                 "आपके {appliance} की विज़िट कल {slot} बजे है।",
        "intro_waiting": "नमस्ते {name} जी। यह VisitSure रिपेयर सर्विस की ओर से एक ऑटोमेटेड कॉल है। "
                         "आपके {appliance} के लिए कल {slot} बजे का समय खाली हुआ है।",
        "menu": "कल की विज़िट पक्की करने के लिए 1 दबाएँ, रद्द करने के लिए 2, और समय बदलने के लिए 3 दबाएँ।",
        "wrong_key": "माफ़ कीजिए, {key} कोई विकल्प नहीं है।",
        "confirmed": "धन्यवाद। आपकी विज़िट कल {slot} बजे के लिए पक्की है।",
        "cancelled": "आपकी विज़िट रद्द कर दी गई है। बताने के लिए धन्यवाद। नमस्ते।",
        "keep_until_new": "ठीक है, दूसरा समय देखते हैं। नया समय बुक होने तक आपका मौजूदा समय बना रहेगा।",
        "ask_problem": "उपकरण में क्या समस्या है?",
        "ask_landmark": "आपके पते के पास कोई पहचान की जगह बताइए।",
        "ask_time_ok": "अगर कोई दूसरा समय चाहिए तो वह भी बताइए।",
        "offer": "कल ये समय खाली हैं: {slots}। आपको कौन सा चाहिए?",
        "offer_one": "इसके अलावा कल सिर्फ़ {slots} का समय खाली है। क्या यह ठीक रहेगा?",
        "slot_full": "माफ़ कीजिए, {slot} का समय भर चुका है।",
        "not_home": "कोई बात नहीं। दूसरा समय देखते हैं।",
        "need_exact": "तकनीशियन सही समय पर आए, इसके लिए मुझे एक निश्चित समय चाहिए।",
        "booked": "हो गया। आपकी विज़िट कल {slot} बजे के लिए बुक है।",
        "complete": "धन्यवाद। तकनीशियन कल {slot} बजे आएँगे। नमस्ते।",
        "not_understood": "माफ़ कीजिए, मुझे पूरी जानकारी नहीं मिली।",
        "danger": "कृपया उपकरण का इस्तेमाल तुरंत बंद करें। अगर सुरक्षित हो, तभी मेन स्विच बंद करें। "
                  "धुआँ या आग दिखे तो दूर रहें। हमारी टीम का एक सदस्य इसे तुरंत देखेगा।",
        "gas": "कृपया उपकरण का इस्तेमाल बंद करें। कोई स्विच न छुएँ और आग न जलाएँ। खिड़कियाँ खोलें और बाहर जाएँ। "
               "हमारी टीम का एक सदस्य इसे तुरंत देखेगा।",
        "opt_out": "परेशानी के लिए माफ़ कीजिए। हम आपको दोबारा कॉल नहीं करेंगे। नमस्ते।",
        "handoff": "यह बात हमारी टीम के एक सदस्य तक पहुँचाई जा रही है, वे आपकी मदद करेंगे। नमस्ते।",
        "faq_unknown": "मेरे पास यह जानकारी नहीं है, इसलिए आपका सवाल हमारी टीम को भेजा जा रहा है।",
        "from_price_list": "हमारी मूल्य सूची के अनुसार:",
        "faq_human": "हमारी टीम का एक सदस्य इस बारे में आपसे बात करेगा।",
        "no_answer": "(जवाब नहीं मिला। हम फिर कोशिश करेंगे।)",
        "gave_up": "(जवाब नहीं मिला। विज़िट का फ़ैसला हमारी टीम करेगी।)",
    },
}


def slot_name(slot: str, language: str) -> str:
    return SLOT_NAMES[language][slot]


def appliance_name(appliance: str, language: str) -> str:
    return APPLIANCES_HI.get(appliance, appliance) if language == "hi" else appliance.lower()


def say(language: str, *keys: str, slot: str | None = None, slots: list[str] | None = None, **values: str) -> str:
    """Join the named messages into one reply."""
    if slot:
        values["slot"] = slot_name(slot, language)
    if slots:
        values["slots"] = ", ".join(slot_name(s, language) for s in slots)
    return " ".join(TEXT[language][key].format(**values) for key in keys)


def offer(language: str, slots: list[str]) -> str:
    return say(language, "offer" if len(slots) > 1 else "offer_one", slots=slots)
