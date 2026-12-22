"""Plain-language wording for the insight cards (en / hi / mr).

HINDI AND MARATHI NEED NATIVE-SPEAKER REVIEW, like every other string in this service.
Every sentence here describes a number that came from the core or from a model; none invents one.
"""
from __future__ import annotations

from typing import Any

LANGS = ("en", "hi", "mr")


def _t(en: str, hi: str, mr: str) -> dict[str, str]:
    return {"en": en, "hi": hi, "mr": mr}


T: dict[str, dict[str, str]] = {
    # ---- advice card -------------------------------------------------------------------------------------
    "adv_irrigate": _t("Water {name} today", "{name} को आज पानी दें", "{name} ला आज पाणी द्या"),
    "adv_no": _t("{name} does not need water today", "{name} को आज पानी की ज़रूरत नहीं", "{name} ला आज पाण्याची गरज नाही"),
    "adv_nosensor": _t("No fresh sensor reading for {name}", "{name} के सेंसर की ताज़ा रीडिंग नहीं", "{name} च्या सेन्सरची ताजी नोंद नाही"),
    "adv_inactive": _t("{name} is switched off", "{name} बंद है", "{name} बंद आहे"),
    "adv_invalid": _t("{name} needs its details completed", "{name} की जानकारी पूरी करें", "{name} ची माहिती पूर्ण करा"),
    "adv_unknown": _t("Advice for {name} is not available right now", "{name} की सलाह अभी उपलब्ध नहीं", "{name} चा सल्ला आत्ता उपलब्ध नाही"),
    "how_taw": _t("In this soil the roots can use about {taw} mm of water.",
                  "इस मिट्टी में जड़ें लगभग {taw} मिमी पानी इस्तेमाल कर सकती हैं।",
                  "या जमिनीत मुळे सुमारे {taw} मिमी पाणी वापरू शकतात."),
    "how_used_hot": _t("About {dep} mm is already used up, and today's heat will use about {etc} mm more.",
                       "करीब {dep} मिमी पानी पहले ही खर्च हो चुका है और आज की गर्मी में लगभग {etc} मिमी और जाएगा।",
                       "सुमारे {dep} मिमी पाणी आधीच वापरले गेले आहे आणि आजच्या उष्णतेत आणखी सुमारे {etc} मिमी जाईल."),
    "how_stress": _t("Crops get stressed once {raw} mm is used up, so water is needed now.",
                     "{raw} मिमी खर्च होने के बाद फ़सल पर तनाव आता है, इसलिए अभी पानी चाहिए।",
                     "{raw} मिमी वापरल्यानंतर पिकावर ताण येतो, म्हणून आता पाणी हवे."),
    "how_fine": _t("Crops get stressed only after {raw} mm is used up, and we are below that.",
                   "{raw} मिमी खर्च होने के बाद ही फ़सल पर तनाव आता है, और अभी हम उससे नीचे हैं।",
                   "{raw} मिमी वापरल्यानंतरच पिकावर ताण येतो, आणि आपण त्याखाली आहोत."),
    "m_moisture": _t("Soil moisture", "मिट्टी की नमी", "जमिनीतील ओलावा"),
    "m_needed": _t("Water needed", "पानी की ज़रूरत", "लागणारे पाणी"),
    "m_pump": _t("Pump time", "पंप का समय", "पंप वेळ"),
    "m_et": _t("Lost to heat today", "आज गर्मी से नुकसान", "आज उष्णतेमुळे घट"),
    "m_rain": _t("Rain counted", "गिनी गई बारिश", "विचारात घेतलेला पाऊस"),
    "m_stage": _t("Crop stage", "फ़सल की अवस्था", "पिकाची अवस्था"),
    "m_share": _t("Of your stored water", "आपके जमा पानी का", "तुमच्या साठ्यातील"),
    "stage_INITIAL": _t("Just planted", "नई बुवाई", "नुकतीच लावणी"),
    "stage_DEVELOPMENT": _t("Growing", "बढ़वार", "वाढीची अवस्था"),
    "stage_MID_SEASON": _t("Flowering and fruiting", "फूल और फल", "फुलोरा व फळधारणा"),
    "stage_LATE_SEASON": _t("Ripening", "पकने की अवस्था", "पक्वतेची अवस्था"),
    # ---- soil forecast ----------------------------------------------------------------------------------
    "soil_dry_now": _t("Soil is already dry", "मिट्टी अभी ही सूखी है", "जमीन आत्ताच कोरडी आहे"),
    "soil_steady": _t("Soil moisture should stay steady", "मिट्टी की नमी लगभग स्थिर रहेगी", "जमिनीतील ओलावा जवळपास स्थिर राहील"),
    "soil_drop": _t("Soil should dry by about {x} points by tomorrow", "कल तक मिट्टी लगभग {x} अंक सूख सकती है", "उद्यापर्यंत जमीन सुमारे {x} अंकांनी कोरडी होऊ शकते"),
    "soil_rise": _t("Soil moisture should rise by about {x} points", "मिट्टी की नमी लगभग {x} अंक बढ़ सकती है", "जमिनीतील ओलावा सुमारे {x} अंकांनी वाढू शकतो"),
    "soil_detail": _t("It is {now}% now and should be near {then}% in 24 hours.", "अभी {now}% है और 24 घंटे में {then}% के आसपास होनी चाहिए।", "आत्ता {now}% आहे आणि 24 तासांत {then}% च्या आसपास असावा."),
    "soil_detail_dry": _t(" The plan above already says to water now.", " ऊपर की योजना पहले ही अभी पानी देने को कहती है।", " वरील योजना आधीच आता पाणी द्यायला सांगते."),
    "soil_watch": _t(" It could reach the dry limit soon, so check again this evening.", " यह जल्द सूखी सीमा तक पहुँच सकती है, इसलिए शाम को फिर देखें।", " तो लवकरच कोरड्या मर्यादेपर्यंत पोहोचू शकतो, म्हणून संध्याकाळी पुन्हा पाहा."),
    "soil_wait_head": _t("Forecast needs about a day of sensor readings", "पूर्वानुमान के लिए करीब एक दिन की सेंसर रीडिंग चाहिए", "अंदाजासाठी सुमारे एक दिवसाच्या सेन्सर नोंदी हव्यात"),
    "soil_wait_hours": _t("We have {hours} hours so far. Keep the sensor reporting and this will switch on by itself.", "अभी तक {hours} घंटे की रीडिंग है। सेंसर चालू रखें, यह अपने आप शुरू हो जाएगा।", "आत्तापर्यंत {hours} तासांच्या नोंदी आहेत. सेन्सर चालू ठेवा, हे आपोआप सुरू होईल."),
    "soil_wait_none": _t("There are no readings yet. Take a sensor reading first.", "अभी कोई रीडिंग नहीं है। पहले सेंसर रीडिंग लें।", "अजून नोंदी नाहीत. आधी सेन्सर नोंद घ्या."),
    "soil_why_low": _t("The model learned from a farm in Italy, not yours, so treat this as a hint rather than a promise.",
                       "यह मॉडल इटली के एक खेत से सीखा है, आपके खेत से नहीं, इसलिए इसे संकेत समझें, वादा नहीं।",
                       "हे मॉडल इटलीतील एका शेतातून शिकले आहे, तुमच्या नव्हे, म्हणून याला संकेत समजा, हमी नाही."),
    "m_now": _t("Now", "अभी", "आत्ता"),
    "m_in24": _t("In 24 hours", "24 घंटे बाद", "24 तासांनंतर"),
    "m_change": _t("Change", "बदलाव", "बदल"),
    # ---- water estimate ---------------------------------------------------------------------------------
    "water_yes": _t("About {litres} litres needed today", "आज करीब {litres} लीटर पानी चाहिए", "आज सुमारे {litres} लिटर पाणी हवे"),
    "water_no": _t("No water needed today", "आज पानी की ज़रूरत नहीं", "आज पाणी देण्याची गरज नाही"),
    "water_wait": _t("Waiting for a sensor reading", "सेंसर रीडिंग का इंतज़ार", "सेन्सर नोंदीची प्रतीक्षा"),
    "water_detail_yes": _t("Run the pump for about {duration} to deliver it.", "इतना पानी देने के लिए पंप लगभग {duration} चलाएँ।", "इतके पाणी देण्यासाठी पंप सुमारे {duration} चालवा."),
    "water_detail_yes_vol": _t("Give it in one run, then check the soil tomorrow.", "एक बार में दें, फिर कल मिट्टी देखें।", "एकाच वेळी द्या, मग उद्या जमीन तपासा."),
    "water_detail_no": _t("The soil still holds enough water. Nothing to do.", "मिट्टी में अभी पर्याप्त पानी है। कुछ करने की ज़रूरत नहीं।", "जमिनीत अजून पुरेसे पाणी आहे. काही करण्याची गरज नाही."),
    "water_detail_wait": _t("Press Take a reading, or check that the sensor is on.", "सेंसर रीडिंग लें, या जाँचें कि सेंसर चालू है।", "सेन्सर नोंद घ्या, किंवा सेन्सर चालू आहे का ते तपासा."),
    "water_model_same": _t("The usual watering pattern for this kind of soil points to a similar amount as yesterday.", "ऐसी मिट्टी के सामान्य पैटर्न के हिसाब से कल जितना ही पानी बनता है।", "अशा जमिनीच्या नेहमीच्या पद्धतीनुसार कालइतकेच पाणी लागेल."),
    "water_model_more": _t("The usual watering pattern points to more water than yesterday.", "सामान्य पैटर्न के हिसाब से कल से ज़्यादा पानी लगेगा।", "नेहमीच्या पद्धतीनुसार कालपेक्षा जास्त पाणी लागेल."),
    "water_model_less": _t("The usual watering pattern points to less water than yesterday.", "सामान्य पैटर्न के हिसाब से कल से कम पानी लगेगा।", "नेहमीच्या पद्धतीनुसार कालपेक्षा कमी पाणी लागेल."),
    "water_model_none": _t("No watering was recorded in the last day, so there is nothing to compare with.", "पिछले दिन में सिंचाई दर्ज नहीं है, इसलिए तुलना के लिए कुछ नहीं।", "गेल्या दिवसात पाणी दिल्याची नोंद नाही, म्हणून तुलना करता येत नाही."),
    "water_model_label": _t("Pattern check", "पैटर्न जाँच", "पद्धत तपासणी"),
    "water_model_why": _t("This only compares with the habits of another farm. The number above comes from your own soil and crop.", "यह सिर्फ़ दूसरे खेत की आदतों से तुलना है। ऊपर की संख्या आपकी अपनी मिट्टी और फ़सल से निकली है।", "ही फक्त दुसऱ्या शेताच्या सवयींशी तुलना आहे. वरील आकडा तुमच्या स्वतःच्या जमिनीवरून व पिकावरून आला आहे."),
    # ---- sensor health ----------------------------------------------------------------------------------
    "sensor_ok": _t("Sensor is working normally", "सेंसर ठीक काम कर रहा है", "सेन्सर नीट चालू आहे"),
    "sensor_suspect": _t("Sensor needs a check", "सेंसर की जाँच करें", "सेन्सर तपासा"),
    "sensor_failed": _t("Sensor has failed", "सेंसर खराब हो गया है", "सेन्सर बिघडला आहे"),
    "sensor_none": _t("No sensor data yet", "अभी सेंसर डेटा नहीं", "अजून सेन्सर माहिती नाही"),
    "sensor_none_detail": _t("Take a sensor reading, or check that the sensor is switched on and connected.", "सेंसर रीडिंग लें, या जाँचें कि सेंसर चालू और जुड़ा हुआ है।", "सेन्सर नोंद घ्या, किंवा सेन्सर चालू व जोडलेला आहे का ते तपासा."),
    "sensor_ok_detail": _t("Readings are arriving on time and look normal.", "रीडिंग समय पर आ रही हैं और सामान्य दिखती हैं।", "नोंदी वेळेवर येत आहेत आणि सामान्य दिसतात."),
    "rule_stale": _t("No reading for {minutes} minutes. Check its power and connection.", "{minutes} मिनट से कोई रीडिंग नहीं आई। बिजली और कनेक्शन जाँचें।", "{minutes} मिनिटांपासून नोंद आलेली नाही. वीज आणि जोडणी तपासा."),
    "rule_flatline": _t("The reading has not changed for hours. The probe may be stuck or out of the soil.", "रीडिंग घंटों से नहीं बदली। प्रोब अटका हो सकता है या मिट्टी से बाहर है।", "नोंद तासन्तास बदललेली नाही. प्रोब अडकला असावा किंवा जमिनीबाहेर आहे."),
    "rule_spike": _t("The reading jumps suddenly. Check that the probe is firmly in the soil.", "रीडिंग अचानक उछलती है। जाँचें कि प्रोब मिट्टी में मज़बूती से लगा है।", "नोंद अचानक उडी मारते. प्रोब जमिनीत घट्ट बसला आहे का ते तपासा."),
    "rule_dropout": _t("Some readings are missing. The connection may be weak.", "कुछ रीडिंग गायब हैं। कनेक्शन कमज़ोर हो सकता है।", "काही नोंदी गहाळ आहेत. जोडणी कमकुवत असू शकते."),
    "rule_out_of_range": _t("A reading was outside 0 to 100%. The sensor may be faulty.", "एक रीडिंग 0 से 100% के बाहर थी। सेंसर खराब हो सकता है।", "एक नोंद 0 ते 100% च्या बाहेर होती. सेन्सर बिघडलेला असू शकतो."),
    "m_last": _t("Last reading", "आख़िरी रीडिंग", "शेवटची नोंद"),
    "m_count": _t("Readings in 24 h", "24 घंटे में रीडिंग", "24 तासांत नोंदी"),
    "m_range": _t("Range", "सीमा", "श्रेणी"),
    "ago_min": _t("{n} min ago", "{n} मिनट पहले", "{n} मिनिटांपूर्वी"),
    "ago_hr": _t("{n} h ago", "{n} घंटे पहले", "{n} तासांपूर्वी"),
    "sensor_note": _t("Soil sensors are checked with simple rules. The pump AI model needs pump data, which this setup does not have.", "मिट्टी के सेंसर सरल नियमों से जाँचे जाते हैं। पंप वाला AI मॉडल पंप डेटा माँगता है, जो इस सेटअप में नहीं है।", "मातीचे सेन्सर साध्या नियमांनी तपासले जातात. पंपचे AI मॉडेल पंपची माहिती मागते, जी या सेटअपमध्ये नाही."),
    # ---- generic -----------------------------------------------------------------------------------------
    "conf_high": _t("High confidence", "भरोसा ज़्यादा", "विश्वास जास्त"),
    "conf_medium": _t("Medium confidence", "भरोसा मध्यम", "विश्वास मध्यम"),
    "conf_low": _t("Low confidence", "भरोसा कम", "विश्वास कमी"),
    "conf_rules": _t("Worked out from your soil, crop and weather", "आपकी मिट्टी, फ़सल और मौसम से निकाला गया", "तुमची जमीन, पीक आणि हवामानावरून काढले"),
    "unavailable": _t("Not available right now", "अभी उपलब्ध नहीं", "आत्ता उपलब्ध नाही"),
    "unit_l": _t("L", "लीटर", "लिटर"),
    "unit_mm": _t("mm", "मिमी", "मिमी"),
    "unit_min": _t("min", "मिनट", "मिनिटे"),
    "week_head": _t("This week on your farm", "इस हफ़्ते आपके खेत में", "या आठवड्यात तुमच्या शेतात"),
    "m_water_used": _t("Water used", "पानी का उपयोग", "वापरलेले पाणी"),
    "m_rain_week": _t("Rain", "बारिश", "पाऊस"),
    "m_runs": _t("Watering runs", "सिंचाई की बार", "पाणी देण्याच्या वेळा"),
}


def tx(key: str, lang: str, **values: Any) -> str:
    entry = T[key]
    return entry.get(lang, entry["en"]).format(**values)


def pretty(n: float, digits: int = 0) -> str:
    """Indian digit grouping: 1,23,456."""
    n = round(float(n), digits)
    whole, _, frac = f"{abs(n):.{digits}f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        whole = ",".join(parts + [tail])
    sign = "-" if n < 0 else ""
    return f"{sign}{whole}" + (f".{frac}" if digits and frac.strip("0") else "")
