"""Spoken replies for the phone actions, in English, Telugu and Hindi."""
from __future__ import annotations

import datetime as dt
import re

from ..tools.weather import te_number

P = {
    "phone_needs_update": ("Update the KOCHERLA Companion app on your phone, then try again.",
                           "మీ ఫోన్‌లో KOCHERLA Companion యాప్‌ని అప్‌డేట్ చేసి మళ్ళీ ప్రయత్నించండి.",
                           "फ़ोन पर KOCHERLA Companion ऐप अपडेट करके फिर कोशिश करें।"),
    # notifications and the screen (notes.py)
    "phone_needs_notifications": ("First allow 'Read notifications' in the KOCHERLA Companion app on your phone.",
                                  "ముందు మీ ఫోన్‌లో KOCHERLA Companion యాప్‌లో 'Read notifications' అనుమతి ఇవ్వండి.",
                                  "पहले फ़ोन पर KOCHERLA Companion ऐप में 'Read notifications' की अनुमति दें।"),
    "phone_needs_screen": ("First allow 'Read the screen when you ask' in the KOCHERLA Companion app on your phone.",
                           "ముందు మీ ఫోన్‌లో KOCHERLA Companion యాప్‌లో 'Read the screen when you ask' అనుమతి ఇవ్వండి.",
                           "पहले फ़ोन पर KOCHERLA Companion ऐप में 'Read the screen when you ask' की अनुमति दें।"),
    "notes_on": ("I'll read your phone's notifications to you as they come.",
                 "మీ ఫోన్‌కి నోటిఫికేషన్లు వచ్చినప్పుడు చదివి వినిపిస్తాను.",
                 "आपके फ़ोन पर सूचनाएँ आते ही पढ़कर सुनाऊँगा।"),
    "notes_off": ("I won't read new notifications any more. You can still ask me what they are.",
                  "ఇకపై కొత్త నోటిఫికేషన్లు చదవను. కావాలంటే ఏమున్నాయో అడగండి.",
                  "अब नई सूचनाएँ नहीं पढ़ूँगा। आप फिर भी पूछ सकते हैं कि क्या आया है।"),
    "note_new": ("New notification.", "కొత్త నోటిఫికేషన్ వచ్చింది.", "नई सूचना आई है।"),
    "notes_new": ("{n} new notifications.", "{n} కొత్త నోటిఫికేషన్లు వచ్చాయి.", "{n} नई सूचनाएँ आई हैं।"),
    "note_latest": ("Your latest notification.", "మీకు వచ్చిన చివరి నోటిఫికేషన్.", "आपकी सबसे नई सूचना।"),
    "notes_one": ("You have one notification.", "మీకు ఒక నోటిఫికేషన్ ఉంది.", "आपके पास एक सूचना है।"),
    "notes_count": ("You have {n} notifications.", "మీకు {n} నోటిఫికేషన్లు ఉన్నాయి.", "आपके पास {n} सूचनाएँ हैं।"),
    "notes_none": ("There are no notifications on your phone.", "మీ ఫోన్‌లో నోటిఫికేషన్లు ఏమీ లేవు.",
                   "आपके फ़ोन पर कोई सूचना नहीं है।"),
    "notes_none_app": ("There are no notifications from {app} on your phone.", "మీ ఫోన్‌లో {app} నుండి నోటిఫికేషన్లు ఏమీ లేవు.",
                       "आपके फ़ोन पर {app} की कोई सूचना नहीं है।"),
    "notes_none_messages": ("There are no new messages in your phone's notifications.",
                            "మీ ఫోన్ నోటిఫికేషన్లలో కొత్త మెసేజ్‌లు ఏమీ లేవు.",
                            "आपके फ़ोन की सूचनाओं में कोई नया मैसेज नहीं है।"),
    "notes_more": ("And {n} older ones.", "ఇంకా {n} పాతవి ఉన్నాయి.", "और {n} पुरानी हैं।"),
    "note_from": ("{name} on {app}", "{app}లో {name}", "{app} पर {name}"),
    # answering a message (reply.py); "who" is "Ravi on WhatsApp"
    "reply_group": ("the group {name} on {app}", "{app}లో {name} గ్రూప్", "{app} पर {name} ग्रुप"),
    "reply_ask": ("Shall I reply “{m}” to {who}? Say yes or no.", "{who}కి “{m}” అని రిప్లై పంపాలా? అవును లేదా వద్దు అని చెప్పండి.",
                  "क्या मैं {who} को “{m}” जवाब भेजूँ? हाँ या नहीं कहिए।"),
    "reply_what": ("What should I say to {who}?", "{who}కి ఏమని రిప్లై ఇవ్వాలి?", "{who} को क्या जवाब दूँ?"),
    "reply_sent": ("Replied to {who}.", "{who}కి రిప్లై పంపాను.", "{who} को जवाब भेज दिया।"),
    "reply_passed": ("I gave your reply for {who} to your phone, but I couldn't see that it was sent. Please check it there.",
                     "{who}కి రిప్లై మీ ఫోన్‌కి ఇచ్చాను, కానీ అది వెళ్ళిందో లేదో చూడలేకపోయాను. ఒకసారి ఫోన్‌లో చూడండి.",
                     "{who} का जवाब फ़ोन को दे दिया, पर पक्का नहीं कर पाया कि वह गया। एक बार फ़ोन में देख लीजिए।"),
    "reply_gone": ("The message of {who} is no longer in your phone's notifications, so I can't answer it from here.",
                   "{who} మెసేజ్ ఇప్పుడు మీ ఫోన్ నోటిఫికేషన్లలో లేదు, అందుకే ఇక్కడి నుండి రిప్లై ఇవ్వలేను.",
                   "{who} का मैसेज अब आपके फ़ोन की सूचनाओं में नहीं है, इसलिए यहाँ से जवाब नहीं दे सकता।"),
    "reply_none": ("There is no message in your phone's notifications that I can answer.",
                   "రిప్లై ఇవ్వడానికి మీ ఫోన్ నోటిఫికేషన్లలో మెసేజ్ ఏదీ లేదు.",
                   "आपके फ़ोन की सूचनाओं में ऐसा कोई मैसेज नहीं है जिसका मैं जवाब दे सकूँ।"),
    "reply_no_chat": ("I can't find a message from {name} in your phone's notifications, so I can't answer it.",
                      "మీ ఫోన్ నోటిఫికేషన్లలో {name} నుండి మెసేజ్ కనిపించలేదు, అందుకే రిప్లై ఇవ్వలేను.",
                      "आपके फ़ोन की सूचनाओं में {name} का मैसेज नहीं मिला, इसलिए जवाब नहीं दे सकता।"),
    "phone_reply_gone": ("That message is no longer in your phone's notifications, so I didn't send your reply.",
                         "ఆ మెసేజ్ ఇప్పుడు మీ ఫోన్ నోటిఫికేషన్లలో లేదు, అందుకే మీ రిప్లై పంపలేదు.",
                         "वह मैसेज अब आपके फ़ोन की सूचनाओं में नहीं है, इसलिए आपका जवाब नहीं भेजा।"),
    "phone_reply_locked": ("That app wants your phone to be unlocked first, so I didn't send your reply.",
                           "ఆ యాప్‌కి ముందు ఫోన్ అన్‌లాక్ కావాలి, అందుకే మీ రిప్లై పంపలేదు.",
                           "उस ऐप के लिए पहले फ़ोन अनलॉक होना चाहिए, इसलिए आपका जवाब नहीं भेजा।"),
    "phone_reply_unknown": ("Your phone didn't tell me whether your reply was sent. Please check it there.",
                            "మీ రిప్లై వెళ్ళిందో లేదో ఫోన్ చెప్పలేదు. ఒకసారి ఫోన్‌లో చూడండి.",
                            "फ़ोन ने नहीं बताया कि आपका जवाब गया या नहीं। एक बार फ़ोन में देख लीजिए।"),
    "messages_last": ("{n} messages. The last one:", "{n} మెసేజ్‌లు. చివరిది:", "{n} मैसेज। आख़िरी:"),
    "hidden_code": ("a hidden code", "దాచిన కోడ్", "छिपा हुआ कोड"),
    "a_link": ("a link", "ఒక లింక్", "एक लिंक"),
    "an_emoji": ("an emoji", "ఒక ఎమోజీ", "एक इमोजी"),
    "ago_now": ("just now", "ఇప్పుడే", "अभी"),
    "ago_minutes_one": ("one minute ago", "ఒక నిమిషం క్రితం", "एक मिनट पहले"),
    "ago_minutes": ("{n} minutes ago", "{n} నిమిషాల క్రితం", "{n} मिनट पहले"),
    "ago_hours_one": ("one hour ago", "ఒక గంట క్రితం", "एक घंटा पहले"),
    "ago_hours": ("{n} hours ago", "{n} గంటల క్రితం", "{n} घंटे पहले"),
    "ago_days_one": ("yesterday", "నిన్న", "कल"),
    "ago_days": ("{n} days ago", "{n} రోజుల క్రితం", "{n} दिन पहले"),
    "screen_app": ("Your phone shows {app}.", "మీ ఫోన్‌లో {app} తెరిచి ఉంది.", "आपके फ़ोन पर {app} खुला है।"),
    "screen_says": ("This is on your phone's screen.", "మీ ఫోన్ స్క్రీన్‌పై ఇది ఉంది.", "आपके फ़ोन की स्क्रीन पर यह है।"),
    "screen_home": ("Your phone is on its home screen.", "మీ ఫోన్ హోమ్ స్క్రీన్‌పై ఉంది.", "आपका फ़ोन होम स्क्रीन पर है।"),
    "screen_locked": ("Your phone is locked, so I can't read its screen. Unlock it, then ask again.",
                      "మీ ఫోన్ లాక్‌లో ఉంది, అందుకే స్క్రీన్ చదవలేను. అన్‌లాక్ చేసి మళ్ళీ అడగండి.",
                      "आपका फ़ोन लॉक है, इसलिए स्क्रीन नहीं पढ़ सकता। अनलॉक करके फिर पूछिए।"),
    "screen_off": ("Your phone's screen is off.", "మీ ఫోన్ స్క్రీన్ ఆఫ్‌లో ఉంది.", "आपके फ़ोन की स्क्रीन बंद है।"),
    "screen_empty": ("I can't find any text on its screen. It may be a picture, a game or a video.",
                     "స్క్రీన్‌పై చదవడానికి టెక్స్ట్ ఏమీ కనిపించలేదు. అది ఫోటో, గేమ్ లేదా వీడియో కావచ్చు.",
                     "स्क्रीन पर पढ़ने लायक टेक्स्ट नहीं मिला। शायद वह फ़ोटो, गेम या वीडियो है।"),
    "screen_more": ("There are {n} more words on the screen.", "స్క్రీన్‌పై ఇంకా {n} పదాలు ఉన్నాయి.",
                    "स्क्रीन पर {n} शब्द और हैं।"),
    # a ringing call: worded without "he" or "she"
    "ring_name": ("{name} is calling your phone.", "మీ ఫోన్‌కి {name} నుండి కాల్ వస్తోంది.",
                  "आपके फ़ोन पर {name} की कॉल आ रही है।"),
    "ring_number": ("{number} is calling your phone.", "మీ ఫోన్‌కి {number} నంబర్ నుండి కాల్ వస్తోంది.",
                    "आपके फ़ोन पर {number} नंबर से कॉल आ रही है।"),
    "ring_hidden": ("A private number is calling your phone.", "మీ ఫోన్‌కి ప్రైవేట్ నంబర్ నుండి కాల్ వస్తోంది.",
                    "आपके फ़ोन पर प्राइवेट नंबर से कॉल आ रही है।"),
    "ring": ("Your phone is ringing.", "మీ ఫోన్ మోగుతోంది.", "आपके फ़ोन की घंटी बज रही है।"),
    "ring_allow": (" To hear who it is, allow 'Say who is calling' in the Companion app.",
                   " ఎవరో చెప్పాలంటే Companion యాప్‌లో 'Say who is calling' అనుమతి ఇవ్వండి.",
                   " कौन है यह जानने के लिए Companion ऐप में 'Say who is calling' की अनुमति दें।"),
    "not_ringing": ("No one is calling your phone right now.", "ఇప్పుడు మీ ఫోన్‌కి ఎవరూ కాల్ చేయడం లేదు.",
                    "अभी आपके फ़ोन पर कोई कॉल नहीं आ रही है।"),
    "on_a_call": ("Your phone is already on a call.", "మీ ఫోన్‌లో ఇప్పుడు కాల్ నడుస్తోంది.", "आपके फ़ोन पर अभी कॉल चल रही है।"),
    "answered": ("Answered. Talk on your phone.", "కాల్ ఎత్తాను. ఫోన్‌లో మాట్లాడండి.",
                 "कॉल उठा ली। फ़ोन पर बात कीजिए।"),
    "answer_failed": ("I asked your phone to answer, but the call did not start.",
                      "కాల్ ఎత్తమని ఫోన్‌కి చెప్పాను, కానీ కాల్ మొదలవలేదు.",
                      "मैंने फ़ोन को कॉल उठाने को कहा, पर कॉल शुरू नहीं हुई।"),
    "announce_on": ("When your phone rings, I'll say who is calling.",
                    "మీ ఫోన్ మోగినప్పుడు ఎవరు కాల్ చేస్తున్నారో చెప్తాను.",
                    "आपके फ़ोन की घंटी बजने पर बताऊँगा कि किसकी कॉल है।"),
    "announce_off": ("I won't announce calls any more.", "ఇకపై కాల్స్ వచ్చినప్పుడు చెప్పను.",
                     "अब कॉल आने पर नहीं बताऊँगा।"),
    # music and videos on the phone
    "media_playing": ("Playing on your phone.", "మీ ఫోన్‌లో ప్లే అవుతోంది.", "आपके फ़ोन पर चल रहा है।"),
    "media_already_playing": ("Something is already playing on your phone.", "మీ ఫోన్‌లో ఇప్పటికే ప్లే అవుతోంది.",
                              "आपके फ़ोन पर पहले से कुछ चल रहा है।"),
    "media_not_started": ("I asked your phone to play, but nothing started. Play something in its music app once, "
                          "then try again.",
                          "ప్లే చేయమని ఫోన్‌కి చెప్పాను, కానీ ఏదీ మొదలవలేదు. ఫోన్‌లో మ్యూజిక్ యాప్‌లో ఒకసారి ఏదైనా ప్లే చేసి "
                          "మళ్ళీ ప్రయత్నించండి.",
                          "मैंने फ़ोन को चलाने को कहा, पर कुछ शुरू नहीं हुआ। फ़ोन के म्यूज़िक ऐप में एक बार कुछ चलाकर फिर "
                          "कोशिश करें।"),
    "media_paused": ("Paused on your phone.", "మీ ఫోన్‌లో పాజ్ చేశాను.", "आपके फ़ोन पर रोक दिया।"),
    "media_still_playing": ("I asked your phone to pause, but something is still playing.",
                            "పాజ్ చేయమని ఫోన్‌కి చెప్పాను, కానీ ఇంకా ప్లే అవుతోంది.",
                            "मैंने फ़ोन को रोकने को कहा, पर अभी भी कुछ चल रहा है।"),
    "media_not_playing": ("Nothing is playing on your phone.", "మీ ఫోన్‌లో ఏదీ ప్లే అవడం లేదు.",
                          "आपके फ़ोन पर कुछ नहीं चल रहा है।"),
    "media_next": ("I asked your phone's player for the next song.", "తర్వాతి పాట పెట్టమని ఫోన్‌కి చెప్పాను.",
                   "मैंने फ़ोन को अगला गाना चलाने को कहा।"),
    "media_previous": ("I asked your phone's player for the previous song.", "ముందటి పాట పెట్టమని ఫోన్‌కి చెప్పాను.",
                       "मैंने फ़ोन को पिछला गाना चलाने को कहा।"),
    "phone_media_song": ("I can't choose a song on your phone yet. Say 'play music on my phone' to carry on with what "
                         "was playing there.",
                         "ఫోన్‌లో ఒక పాటను ఎంచుకోవడం నాకు ఇంకా రాదు. అక్కడ ఆగిన పాట కొనసాగించడానికి 'ఫోన్‌లో పాటలు పెట్టు' "
                         "అని చెప్పండి.",
                         "फ़ोन पर कोई गाना चुनना मुझे अभी नहीं आता। वहाँ जो चल रहा था उसे जारी रखने के लिए 'फ़ोन पर गाने "
                         "चलाओ' कहिए।"),
    "phone_on_a_call": ("There is a call on your phone right now, so I left its music alone.",
                        "మీ ఫోన్‌లో ఇప్పుడు కాల్ ఉంది, అందుకే మ్యూజిక్ ముట్టుకోలేదు.",
                        "आपके फ़ोन पर अभी कॉल है, इसलिए मैंने म्यूज़िक नहीं छेड़ा।"),
    "torch_on": ("Your phone's flashlight is on.", "మీ ఫోన్ ఫ్లాష్‌లైట్ ఆన్ అయింది.", "आपके फ़ोन की फ़्लैशलाइट चालू है।"),
    "torch_off": ("Your phone's flashlight is off.", "మీ ఫోన్ ఫ్లాష్‌లైట్ ఆఫ్ అయింది.", "आपके फ़ोन की फ़्लैशलाइट बंद है।"),
    "torch_failed": ("Your phone's flashlight did not change.", "మీ ఫోన్ ఫ్లాష్‌లైట్ మారలేదు.",
                     "आपके फ़ोन की फ़्लैशलाइट नहीं बदली।"),
    "phone_no_flash": ("Your phone has no flashlight.", "మీ ఫోన్‌లో ఫ్లాష్‌లైట్ లేదు.", "आपके फ़ोन में फ़्लैशलाइट नहीं है।"),
    "phone_flash_busy": ("Your phone's camera is in use, so I can't change the flashlight. Close the camera and try "
                         "again.",
                         "మీ ఫోన్ కెమెరా వాడుకలో ఉంది, అందుకే ఫ్లాష్‌లైట్ మార్చలేకపోయాను. కెమెరా మూసేసి మళ్ళీ ప్రయత్నించండి.",
                         "आपके फ़ोन का कैमरा इस्तेमाल में है, इसलिए फ़्लैशलाइट नहीं बदल पाया। कैमरा बंद करके फिर कोशिश करें।"),
    # the phone's own clock app
    "alarm_set": ("Alarm set for {time} on your phone.", "మీ ఫోన్‌లో {time} అలారం పెట్టాను.",
                  "आपके फ़ोन में {time} का अलार्म लगा दिया।"),
    # an earlier alarm hides it; not said, because that one can be another app's (Samsung's Find My Mobile has one)
    "alarm_set_unseen": ("I asked your phone's clock for an alarm at {time}, but I couldn't check that it was saved.",
                         "మీ ఫోన్ క్లాక్‌లో {time} అలారం పెట్టమన్నాను, కానీ అది సేవ్ అయిందో లేదో చూడలేకపోయాను.",
                         "मैंने फ़ोन की घड़ी में {time} का अलार्म लगाने को कहा, पर पक्का नहीं कर पाया कि वह सेव हुआ।"),
    "alarm_not_seen": ("I asked your phone's clock for an alarm at {time}, but I couldn't see it there. Please check "
                       "your phone.",
                       "మీ ఫోన్ క్లాక్‌లో {time} అలారం పెట్టమన్నాను, కానీ అది కనిపించలేదు. ఒకసారి ఫోన్‌లో చూడండి.",
                       "मैंने फ़ोन की घड़ी में {time} का अलार्म लगाने को कहा, पर वह दिखा नहीं। एक बार फ़ोन में देख लीजिए।"),
    # the phone shows its lock screen now; if it is not unlocked there, its clock is not asked
    "alarm_waiting": ("Your phone is locked. Unlock it now, and the alarm for {time} will be set.",
                      "మీ ఫోన్ లాక్‌లో ఉంది. ఇప్పుడు అన్‌లాక్ చేస్తే {time} అలారం పెడుతుంది.",
                      "आपका फ़ोन लॉक है। अभी अनलॉक करें, तो {time} का अलार्म लग जाएगा।"),
    "clock_locked": ("Your phone stayed locked, so I couldn't use its clock. Unlock it and ask me again.",
                     "మీ ఫోన్ లాక్‌లోనే ఉంది, అందుకే దాని క్లాక్ వాడలేకపోయాను. అన్‌లాక్ చేసి మళ్ళీ అడగండి.",
                     "आपका फ़ोन लॉक ही रहा, इसलिए मैं उसकी घड़ी इस्तेमाल नहीं कर सका। अनलॉक करके फिर कहिए।"),
    "phone_alarm_when": ("What time should the alarm on your phone ring? For example, say: set an alarm for 6:30 AM on "
                         "my phone.",
                         "ఫోన్‌లో అలారం ఏ సమయానికి పెట్టాలి? ఉదాహరణకు: ఫోన్‌లో ఉదయం ఆరున్నరకి అలారం పెట్టు.",
                         "फ़ोन पर अलार्म कितने बजे का लगाना है? जैसे: फ़ोन पर सुबह साढ़े छह बजे का अलार्म लगाओ।"),
    "phone_alarm_once": ("On your phone I can only set an alarm that rings once, within the next 24 hours. For other "
                         "days, use the phone's clock app.",
                         "మీ ఫోన్‌లో వచ్చే ఇరవై నాలుగు గంటల్లో ఒక్కసారి మోగే అలారం మాత్రమే పెట్టగలను. వేరే రోజుల కోసం ఫోన్ క్లాక్ యాప్ "
                         "వాడండి.",
                         "आपके फ़ोन पर मैं सिर्फ़ अगले 24 घंटों में एक बार बजने वाला अलार्म लगा सकता हूँ। दूसरे दिनों के लिए फ़ोन "
                         "का क्लॉक ऐप इस्तेमाल करें।"),
    "phone_alarm_past": ("That time has already passed today.", "ఈ రోజు ఆ సమయం దాటిపోయింది.", "आज वह समय निकल चुका है।"),
    "timer_started": ("I asked your phone's clock to start a timer for {dur}.",
                      "మీ ఫోన్ క్లాక్‌లో {dur} టైమర్ మొదలుపెట్టమన్నాను.",
                      "मैंने फ़ोन की घड़ी में {dur} का टाइमर शुरू करने को कहा।"),
    "timer_waiting": ("Your phone is locked. Unlock it now, and the timer for {dur} will start.",
                      "మీ ఫోన్ లాక్‌లో ఉంది. ఇప్పుడు అన్‌లాక్ చేస్తే {dur} టైమర్ మొదలవుతుంది.",
                      "आपका फ़ोन लॉक है। अभी अनलॉक करें, तो {dur} का टाइमर शुरू हो जाएगा।"),
    "phone_timer_how_long": ("How long should the timer on your phone be? For example, say: set a 10 minute timer on my "
                             "phone.",
                             "ఫోన్‌లో టైమర్ ఎంతసేపు పెట్టాలి? ఉదాహరణకు: ఫోన్‌లో పది నిమిషాల టైమర్ పెట్టు.",
                             "फ़ोन पर कितनी देर का टाइमर लगाना है? जैसे: फ़ोन पर दस मिनट का टाइमर लगाओ।"),
    "phone_timer_too_long": ("A timer on your phone can run for 24 hours at most.",
                             "ఫోన్‌లో టైమర్ ఇరవై నాలుగు గంటల వరకే పెట్టగలను.",
                             "फ़ोन पर टाइमर ज़्यादा से ज़्यादा 24 घंटे का लग सकता है।"),
    "clock_alarms": ("Opened the alarms on your phone.", "మీ ఫోన్‌లో అలారాలు తెరిచాను.", "आपके फ़ोन पर अलार्म खोल दिए।"),
    "clock_timers": ("Opened the timers on your phone.", "మీ ఫోన్‌లో టైమర్లు తెరిచాను.", "आपके फ़ोन पर टाइमर खोल दिए।"),
    "clock_change_alarms": ("I can't change or stop alarms on your phone, so I opened them there for you.",
                            "మీ ఫోన్‌లో అలారాలను నేను మార్చలేను, ఆపలేను. అందుకే వాటిని ఫోన్‌లో తెరిచాను.",
                            "आपके फ़ोन के अलार्म मैं बदल या बंद नहीं कर सकता, इसलिए उन्हें फ़ोन पर खोल दिया।"),
    "clock_change_timers": ("I can't change or stop timers on your phone, so I opened them there for you.",
                            "మీ ఫోన్‌లో టైమర్లను నేను మార్చలేను, ఆపలేను. అందుకే వాటిని ఫోన్‌లో తెరిచాను.",
                            "आपके फ़ोन के टाइमर मैं बदल या बंद नहीं कर सकता, इसलिए उन्हें फ़ोन पर खोल दिया।"),
    "clock_waiting": ("Your phone is locked. Unlock it now, and its clock will open.",
                      "మీ ఫోన్ లాక్‌లో ఉంది. ఇప్పుడు అన్‌లాక్ చేస్తే క్లాక్ తెరుచుకుంటుంది.",
                      "आपका फ़ोन लॉक है। अभी अनलॉक करें, तो उसकी घड़ी खुल जाएगी।"),
    "phone_no_clock": ("Your phone has no clock app that takes alarms from other apps.",
                       "వేరే యాప్‌ల నుండి అలారాలు తీసుకునే క్లాక్ యాప్ మీ ఫోన్‌లో లేదు.",
                       "आपके फ़ोन में ऐसा क्लॉक ऐप नहीं है जो दूसरे ऐप से अलार्म ले।"),
    "phone_off": ("Phone control is turned off. Turn it on in KOCHERLA's Mobile page.",
                  "ఫోన్ కంట్రోల్ ఆఫ్‌లో ఉంది. KOCHERLA మొబైల్ పేజీలో ఆన్ చేయండి.",
                  "फ़ोन कंट्रोल बंद है। KOCHERLA के मोबाइल पेज में इसे चालू करें।"),
    "phone_offline": ("Your phone is not connected. Open the KOCHERLA Companion app on it.",
                      "మీ ఫోన్ కనెక్ట్ కాలేదు. ఫోన్‌లో KOCHERLA Companion యాప్ తెరవండి.",
                      "आपका फ़ोन कनेक्ट नहीं है। फ़ोन पर KOCHERLA Companion ऐप खोलें।"),
    "phone_timeout": ("Your phone did not answer in time.", "మీ ఫోన్ సమయానికి స్పందించలేదు.",
                      "आपके फ़ोन ने समय पर जवाब नहीं दिया।"),
    "phone_no_apps": ("Your phone has not sent its app list yet. Try again in a moment.",
                      "మీ ఫోన్ ఇంకా యాప్‌ల జాబితా పంపలేదు. కాసేపట్లో మళ్ళీ ప్రయత్నించండి.",
                      "आपके फ़ोन ने अभी ऐप सूची नहीं भेजी है। थोड़ी देर में फिर कोशिश करें।"),
    "phone_app_not_found": ("I couldn't find {app} on your phone.", "మీ ఫోన్‌లో {app} కనిపించలేదు.",
                            "आपके फ़ोन पर {app} नहीं मिला।"),
    "phone_lock_needs_admin": ("To lock your phone, turn on 'Lock like the side key' in the Companion app first.",
                               "ఫోన్ లాక్ చేయడానికి, ముందు Companion యాప్‌లో 'Lock like the side key' ఆన్ చేయండి.",
                               "फ़ोन लॉक करने के लिए पहले Companion ऐप में 'Lock like the side key' चालू करें।"),
    "phone_needs_overlay": ("Allow 'Display over other apps' for the Companion app, then try again.",
                            "Companion యాప్‌కి 'ఇతర యాప్‌లపై చూపించు' అనుమతి ఇచ్చి మళ్ళీ ప్రయత్నించండి.",
                            "Companion ऐप को 'दूसरे ऐप्स के ऊपर दिखाएँ' की अनुमति दें, फिर कोशिश करें।"),
    # find my phone (find.py)
    "find_ringing": ("Your phone is ringing at full volume. Say “stop ringing” when you find it.",
                     "మీ ఫోన్ ఫుల్ వాల్యూమ్‌తో మోగుతోంది. దొరికాక “రింగ్ ఆపు” అని చెప్పండి.",
                     "आपका फ़ोन पूरी आवाज़ में बज रहा है। मिल जाए तो “रिंग बंद करो” कहिए।"),
    "find_low": ("Your phone is ringing, but it only let me turn it up to {level} percent. Say “stop ringing” when you find it.",
                 "మీ ఫోన్ మోగుతోంది, కానీ వాల్యూమ్ {level} శాతం వరకే పెంచనిచ్చింది. దొరికాక “రింగ్ ఆపు” అని చెప్పండి.",
                 "आपका फ़ोन बज रहा है, पर उसने आवाज़ {level} प्रतिशत तक ही बढ़ाने दी। मिल जाए तो “रिंग बंद करो” कहिए।"),
    "find_muted": ("Do Not Disturb on your phone mutes everything, even alarms, so you won't hear it. Look for its screen: it is lit.",
                   "మీ ఫోన్‌లో డు నాట్ డిస్టర్బ్ అన్ని శబ్దాలను ఆపేసింది, అందుకే రింగ్ వినిపించదు. వెలుగుతున్న స్క్రీన్ కోసం చూడండి.",
                   "आपके फ़ोन पर डू नॉट डिस्टर्ब ने सारी आवाज़ें बंद कर रखी हैं, इसलिए घंटी सुनाई नहीं देगी। जलती हुई स्क्रीन ढूँढिए।"),
    "find_muted_dark": ("Do Not Disturb on your phone mutes everything, even alarms, so I can't make it heard.",
                        "మీ ఫోన్‌లో డు నాట్ డిస్టర్బ్ అన్ని శబ్దాలను ఆపేసింది, అందుకే దాన్ని వినిపించేలా చేయలేను.",
                        "आपके फ़ोन पर डू नॉट डिस्टर्ब ने सारी आवाज़ें बंद कर रखी हैं, इसलिए उसे बजाकर सुना नहीं सकता।"),
    "find_in_call": ("There is a call on your phone right now, so I didn't make it ring.",
                     "మీ ఫోన్‌లో ఇప్పుడు కాల్ ఉంది, అందుకే రింగ్ చేయలేదు.",
                     "आपके फ़ोन पर अभी कॉल है, इसलिए उसे नहीं बजाया।"),
    "find_no_sound": ("I asked your phone to ring, but it couldn't play a sound.",
                      "రింగ్ చేయమని ఫోన్‌కి చెప్పాను, కానీ అది శబ్దం చేయలేకపోయింది.",
                      "मैंने फ़ोन को बजने को कहा, पर वह आवाज़ नहीं कर पाया।"),
    "find_unknown": ("I asked your phone to ring, but it did not say whether it does.",
                     "రింగ్ చేయమని ఫోన్‌కి చెప్పాను, కానీ మోగుతోందో లేదో చెప్పలేదు.",
                     "मैंने फ़ोन को बजने को कहा, पर उसने नहीं बताया कि बज रहा है या नहीं।"),
    "find_offline": ("Your phone isn't connected, so I can't make it ring.", "మీ ఫోన్ కనెక్ట్ అయి లేదు, అందుకే రింగ్ చేయలేను.",
                     "आपका फ़ोन कनेक्ट नहीं है, इसलिए उसे बजा नहीं सकता।"),
    "find_offline_ago": (" It was connected until {ago}.", " {ago} వరకు కనెక్ట్ అయి ఉంది.", " वह {ago} तक कनेक्ट था।"),
    "find_offline_try": (" Try calling it from another phone.", " వేరే ఫోన్ నుండి దానికి కాల్ చేసి చూడండి.",
                         " किसी दूसरे फ़ोन से उस पर कॉल करके देखिए।"),
    "find_stopped": ("Okay, your phone is quiet again.", "సరే, మీ ఫోన్ మోగడం ఆపేసింది.", "ठीक है, आपका फ़ोन अब चुप है।"),
    "find_not_ringing": ("Your phone isn't ringing.", "మీ ఫోన్ ఇప్పుడు మోగడం లేదు.", "आपका फ़ोन अभी नहीं बज रहा है।"),
    "find_call": ("That is someone calling your phone. Say “decline the call” to cut it.",
                  "మీ ఫోన్‌కి ఎవరో కాల్ చేస్తున్నారు. కట్ చేయాలంటే “కాల్ కట్ చేయి” అని చెప్పండి.",
                  "आपके फ़ोन पर किसी की कॉल आ रही है। काटनी हो तो “कॉल काट दो” कहिए।"),
    "find_stop_offline": ("Your phone isn't connected now. If it still rings, tap “Found it” on it. It stops by itself after two minutes.",
                          "మీ ఫోన్ ఇప్పుడు కనెక్ట్ అయి లేదు. అది ఇంకా మోగుతుంటే దానిపై “Found it” నొక్కండి. రెండు నిమిషాల తర్వాత అదే ఆగిపోతుంది.",
                          "आपका फ़ोन अभी कनेक्ट नहीं है। वह अब भी बज रहा हो तो उस पर “Found it” दबाइए। दो मिनट बाद वह अपने आप रुक जाता है।"),
    "find_stop_unknown": ("I asked your phone to stop ringing, but it did not say whether it did.",
                          "మోగడం ఆపమని ఫోన్‌కి చెప్పాను, కానీ ఆపిందో లేదో చెప్పలేదు.",
                          "मैंने फ़ोन को रुकने को कहा, पर उसने नहीं बताया कि रुका या नहीं।"),
    "phone_error": ("Your phone could not do that: {error}", "మీ ఫోన్ అది చేయలేకపోయింది: {error}",
                    "आपका फ़ोन यह नहीं कर पाया: {error}"),
    "unlocked": ("Your phone is unlocked.", "మీ ఫోన్ అన్‌లాక్ అయింది.", "आपका फ़ोन अनलॉक हो गया।"),
    "already_unlocked": ("Your phone is already unlocked.", "మీ ఫోన్ ఇప్పటికే అన్‌లాక్‌లో ఉంది.",
                         "आपका फ़ोन पहले से अनलॉक है।"),
    "needs_you": ("Your phone is asking for your PIN or face. Unlock it on the phone.",
                  "మీ ఫోన్ PIN లేదా ఫేస్ అడుగుతోంది. ఫోన్‌లో అన్‌లాక్ చేయండి.",
                  "आपका फ़ोन PIN या चेहरा माँग रहा है। फ़ोन पर अनलॉक करें।"),
    "cancelled": ("The unlock was cancelled on the phone.", "ఫోన్‌లో అన్‌లాక్ రద్దయింది.",
                  "फ़ोन पर अनलॉक रद्द हो गया।"),
    "unlock_unknown": ("I asked your phone to unlock, but it did not say whether it did.",
                       "ఫోన్‌ని అన్‌లాక్ చేయమన్నాను, కానీ అయిందో లేదో చెప్పలేదు.",
                       "मैंने फ़ोन को अनलॉक करने को कहा, पर उसने नहीं बताया कि हुआ या नहीं।"),
    "woke": ("Your phone's screen is on.", "మీ ఫోన్ స్క్రీన్ ఆన్ అయింది.", "आपके फ़ोन की स्क्रीन चालू हो गई।"),
    "wake_failed": ("Your phone's screen did not turn on.", "మీ ఫోన్ స్క్రీన్ ఆన్ కాలేదు.",
                    "आपके फ़ोन की स्क्रीन चालू नहीं हुई।"),
    "locked": ("Your phone is locked.", "మీ ఫోన్ లాక్ అయింది.", "आपका फ़ोन लॉक हो गया।"),
    "locked_admin": ("Your phone is locked. It used the admin lock, so it will ask for your PIN next time. Turn on "
                     "'Lock like the side key' in the Companion app to avoid that.",
                     "మీ ఫోన్ లాక్ అయింది. అడ్మిన్ లాక్ వాడాను, కాబట్టి తర్వాత PIN అడుగుతుంది. అది రాకుండా Companion "
                     "యాప్‌లో 'Lock like the side key' ఆన్ చేయండి.",
                     "आपका फ़ोन लॉक हो गया। एडमिन लॉक इस्तेमाल हुआ, इसलिए अगली बार PIN माँगेगा। इससे बचने के लिए "
                     "Companion ऐप में 'Lock like the side key' चालू करें।"),
    "lock_failed": ("Your phone did not lock.", "మీ ఫోన్ లాక్ కాలేదు.", "आपका फ़ोन लॉक नहीं हुआ।"),
    "closed": ("Closed {app} on your phone.", "మీ ఫోన్‌లో {app} మూసేశాను.", "आपके फ़ोन पर {app} बंद कर दिया।"),
    "close_home": ("I went to your phone's home screen. Allow Usage access in the Companion app so I can check "
                   "which app was open.",
                   "మీ ఫోన్ హోమ్ స్క్రీన్‌కి వెళ్ళాను. ఏ యాప్ తెరిచి ఉందో చూడడానికి Companion యాప్‌లో Usage access అనుమతి ఇవ్వండి.",
                   "मैं आपके फ़ोन की होम स्क्रीन पर गया। कौन सा ऐप खुला था यह देखने के लिए Companion ऐप में Usage access "
                   "की अनुमति दें।"),
    "close_failed": ("I asked your phone to close {app}, but I couldn't confirm it closed.",
                     "మీ ఫోన్‌లో {app} మూసేయమన్నాను, కానీ మూసిందో లేదో తెలియలేదు.",
                     "मैंने फ़ोन पर {app} बंद करने को कहा, पर पक्का नहीं हो पाया कि बंद हुआ।"),
    "close_not_open": ("{app} is not open on your phone's screen.", "మీ ఫోన్ స్క్రీన్ మీద {app} తెరిచి లేదు.",
                       "आपके फ़ोन की स्क्रीन पर {app} खुला नहीं है।"),
    "close_locked": ("Your phone is locked, so no app is open on its screen.",
                     "మీ ఫోన్ లాక్‌లో ఉంది, కాబట్టి స్క్రీన్ మీద ఏ యాప్ తెరిచి లేదు.",
                     "आपका फ़ोन लॉक है, इसलिए उसकी स्क्रीन पर कोई ऐप खुला नहीं है।"),
    "phone_needs_call_permission": ("To make, answer and decline calls, allow 'Phone calls' in the Companion app.",
                                    "కాల్స్ చేయడానికి, ఎత్తడానికి, కట్ చేయడానికి Companion యాప్‌లో 'Phone calls' అనుమతి ఇవ్వండి.",
                                    "कॉल करने, उठाने और काटने के लिए Companion ऐप में 'Phone calls' की अनुमति दें।"),
    "phone_needs_write_settings": ("To change the brightness, allow 'Modify system settings' in the Companion app.",
                                   "బ్రైట్‌నెస్ మార్చడానికి Companion యాప్‌లో 'Modify system settings' అనుమతి ఇవ్వండి.",
                                   "ब्राइटनेस बदलने के लिए Companion ऐप में 'Modify system settings' की अनुमति दें।"),
    "phone_contact_not_found": ("I don't have a number for {name}. Add it on KOCHERLA's Contacts page.",
                                "{name} నంబర్ నా దగ్గర లేదు. KOCHERLA కాంటాక్ట్స్ పేజీలో చేర్చండి.",
                                "मेरे पास {name} का नंबर नहीं है। इसे KOCHERLA के कॉन्टैक्ट्स पेज में जोड़ें।"),
    "phone_contact_ambiguous": ("More than one contact matches {name}. Please say the full name.",
                                "{name} పేరుతో ఒకటి కంటే ఎక్కువ కాంటాక్ట్స్ ఉన్నాయి. పూర్తి పేరు చెప్పండి.",
                                "{name} नाम से एक से ज़्यादा कॉन्टैक्ट हैं। पूरा नाम बताइए।"),
    "phone_bad_number": ("That doesn't sound like a phone number.", "అది ఫోన్ నంబర్‌లా లేదు.",
                         "यह फ़ोन नंबर जैसा नहीं लगता।"),
    "phone_no_dialer": ("Your phone has no dialer app.", "మీ ఫోన్‌లో డయలర్ యాప్ లేదు.",
                        "आपके फ़ोन में डायलर ऐप नहीं है।"),
    "phone_unsupported": ("Your phone's Android version can't do that.", "మీ ఫోన్ Android వెర్షన్ అది చేయలేదు.",
                          "आपके फ़ोन का Android वर्ज़न यह नहीं कर सकता।"),
    "phone_volume_failed": ("Your phone did not allow the volume change.", "మీ ఫోన్ వాల్యూమ్ మార్చనివ్వలేదు.",
                            "आपके फ़ोन ने वॉल्यूम बदलने नहीं दिया।"),
    "volume": ("Your phone's media volume is {level} percent.", "మీ ఫోన్ మీడియా వాల్యూమ్ {level} శాతం.",
               "आपके फ़ोन का मीडिया वॉल्यूम {level} प्रतिशत है।"),
    "volume_held": ("Your phone kept its media volume at {level} percent. With headphones in, Android asks on the "
                    "phone before a loud volume.",
                    "మీ ఫోన్ మీడియా వాల్యూమ్ {level} శాతం దగ్గరే ఉంది. హెడ్‌ఫోన్స్ ఉంటే, ఎక్కువ వాల్యూమ్‌కి ముందు ఫోన్ అడుగుతుంది.",
                    "आपके फ़ोन का मीडिया वॉल्यूम {level} प्रतिशत पर ही है। हेडफ़ोन लगे हों तो तेज़ वॉल्यूम से पहले फ़ोन "
                    "पूछता है।"),
    "brightness": ("Your phone's brightness is {level} percent.", "మీ ఫోన్ బ్రైట్‌నెస్ {level} శాతం.",
                   "आपके फ़ोन की ब्राइटनेस {level} प्रतिशत है।"),
    "brightness_auto_off": (" I turned off adaptive brightness so it stays.",
                            " అది మారకుండా అడాప్టివ్ బ్రైట్‌నెస్ ఆఫ్ చేశాను.",
                            " यह बनी रहे, इसलिए अडैप्टिव ब्राइटनेस बंद कर दी।"),
    "brightness_failed": ("Your phone did not keep the new brightness.", "మీ ఫోన్ కొత్త బ్రైట్‌నెస్ ఉంచలేదు.",
                          "आपके फ़ोन ने नई ब्राइटनेस नहीं रखी।"),
    "dialer": ("Opened the dialer on your phone.", "మీ ఫోన్‌లో డయలర్ తెరిచాను.", "आपके फ़ोन पर डायलर खोल दिया।"),
    "dialer_number": ("Opened the dialer on your phone with the number typed in. Tap call when you're ready.",
                      "మీ ఫోన్‌లో డయలర్‌లో నంబర్ పెట్టాను. సిద్ధంగా ఉన్నప్పుడు కాల్ నొక్కండి.",
                      "आपके फ़ोन के डायलर में नंबर डाल दिया। तैयार हों तो कॉल दबाइए।"),
    "phone_still_locked": ("Your phone is locked. Unlock it, then ask again.",
                           "మీ ఫోన్ లాక్‌లో ఉంది. అన్‌లాక్ చేసి మళ్ళీ అడగండి.",
                           "आपका फ़ोन लॉक है। अनलॉक करके फिर कहिए।"),
    "calling": ("Calling {name} on your phone.", "మీ ఫోన్ నుండి {name}కి కాల్ చేస్తున్నాను.",
                "आपके फ़ोन से {name} को कॉल कर रहा हूँ।"),
    "call_not_started": ("Your phone did not start the call. It may be asking which SIM to use.",
                         "మీ ఫోన్ కాల్ మొదలుపెట్టలేదు. ఏ SIM వాడాలో అడుగుతుండవచ్చు.",
                         "आपके फ़ोन ने कॉल शुरू नहीं की। शायद वह पूछ रहा है कि कौन सा SIM इस्तेमाल करें।"),
    "call_busy": ("A call is already on your phone, so I didn't call.", "మీ ఫోన్‌లో ఇప్పటికే కాల్ నడుస్తోంది, అందుకే కాల్ చేయలేదు.",
                  "आपके फ़ोन पर पहले से कॉल चल रही है, इसलिए कॉल नहीं की।"),
    "declined": ("Declined the call.", "కాల్ కట్ చేశాను.", "कॉल काट दी।"),
    "call_ended": ("Ended the call.", "కాల్ ముగించాను.", "कॉल खत्म कर दी।"),
    "no_call": ("There is no call on your phone right now.", "మీ ఫోన్‌లో ఏ కాల్ లేదు.", "आपके फ़ोन पर कोई कॉल नहीं है।"),
    "call_still_on": ("I asked your phone to end the call, but it is still on.",
                      "కాల్ ముగించమని ఫోన్‌కి చెప్పాను, కానీ ఇంకా నడుస్తోంది.",
                      "मैंने फ़ोन को कॉल खत्म करने को कहा, पर वह अभी भी चल रही है।"),
    "opening": ("Opening {app} on your phone.", "మీ ఫోన్‌లో {app} తెరుస్తున్నాను.", "आपके फ़ोन पर {app} खोल रहा हूँ।"),
    "battery": ("Your phone's battery is at {pct} percent{charging}.", "మీ ఫోన్ బ్యాటరీ {pct} శాతం ఉంది{charging}.",
                "आपके फ़ोन की बैटरी {pct} प्रतिशत है{charging}।"),
    "charging": (", and charging", ", ఛార్జ్ అవుతోంది", ", और चार्ज हो रही है"),
    "apps": ("Your phone has {n} apps, including {names}.", "మీ ఫోన్‌లో {n} యాప్‌లు ఉన్నాయి, ఉదాహరణకు {names}.",
             "आपके फ़ोन में {n} ऐप हैं, जैसे {names}।"),
}
_I = {"en": 0, "te": 1, "hi": 2}


def _p(key: str, lang: str, **kw) -> str:
    return P[key][_I.get(lang, 0)].format(**kw)


def text(key: str, lang: str, **kw) -> str:
    """One of the texts above; a number is written out for the Telugu voice."""
    if lang == "te" and isinstance(kw.get("n"), int):
        kw["n"] = te_number(kw["n"])
    return _p(key, lang, **kw)


def spoken_number(number: str, lang: str) -> str:
    """"+919876543210" -> "9 8 7 6 5, 4 3 2 1 0": digit by digit, without India's country code."""
    d = re.sub(r"\D", "", number)
    if len(d) == 12 and d.startswith("91"):
        d = d[2:]
    size = 5 if len(d) == 10 and d[0] in "6789" else 4  # an Indian mobile number is said in two halves
    return ", ".join(" ".join(te_number(int(x)) if lang == "te" else x for x in d[i:i + size])
                     for i in range(0, len(d), size))


def ring_phrase(who: dict, lang: str) -> str:
    """Who is calling (tools.caller_of), as said when the phone rings."""
    if who.get("name"):
        from ..actions.phrases import _spoken_name

        return _p("ring_name", lang, name=_spoken_name("", who.get("names") or [who["name"]], lang))
    if who.get("number"):
        return _p("ring_number", lang, number=spoken_number(who["number"], lang))
    return _p("ring_hidden" if who.get("hidden") else "ring", lang)


_DAY = {"today": ("today", "ఈరోజు", "आज"), "tomorrow": ("tomorrow", "రేపు", "कल")}


def _clock(r: dict, lang: str) -> str:
    """"6:30 AM tomorrow": the day is said too, so a time that was heard wrong is noticed."""
    from ..actions.phrases import te_at

    t = dt.time(*map(int, r.get("at", "0:00").split(":")))
    day = _DAY.get(r.get("day"), ("", "", ""))[_I.get(lang, 0)]
    said = te_at(t) if lang == "te" else t.strftime("%I:%M %p").lstrip("0")
    return (f"{day} {said}" if lang in ("te", "hi") else f"{said} {day}").strip()


def phone_phrase(tool: str, res: dict, lang: str) -> str:
    n = te_number if lang == "te" else (lambda x: x)
    status = res.get("status")
    if status == "error":
        code = res.get("code", "")
        if code == "phone_app_not_found":
            return _p(code, lang, app=(res.get("args") or {}).get("app", ""))
        if code in ("phone_contact_not_found", "phone_contact_ambiguous"):
            return _p(code, lang, name=(res.get("args") or {}).get("contact", ""))
        if code in P:
            return _p(code, lang)
        return _p("phone_error", lang, error=res.get("error", ""))
    r = res.get("result") or {}
    if tool == "phone_notifications":  # in routines and multi-step commands; a voice turn reads them itself
        from .notes import notes_answer

        return notes_answer(r, lang)[0]
    if tool == "phone_screen":
        from .notes import screen_answer

        return screen_answer(r, lang)[0]
    if tool == "phone_reply":
        from .reply import who

        return _p("reply_sent" if r.get("verified") else "reply_passed", lang, who=who(r["chat"], lang))
    if tool == "phone_read_notifications":
        return _p("notes_on" if r.get("on") else "notes_off", lang)
    if tool == "phone_unlock":
        return _p(r.get("state") if r.get("state") in P else "unlock_unknown", lang)
    if tool == "phone_wake":
        return _p("woke" if r.get("screen_on") else "wake_failed", lang)
    if tool == "phone_lock":
        if not r.get("locked"):
            return _p("lock_failed", lang)
        return _p("locked_admin" if r.get("method") == "admin" else "locked", lang)
    if tool == "phone_close_app":
        key = {"closed": "closed", "home": "close_home", "not_in_front": "close_not_open",
               "on_home": "close_not_open", "locked": "close_locked"}.get(r.get("state"), "close_failed")
        return _p(key, lang, app=r.get("app", ""))
    if tool == "phone_volume":
        if not isinstance(r.get("level"), int):
            return _p("phone_volume_failed", lang)
        return _p("volume" if r.get("verified") else "volume_held", lang, level=n(r["level"]))
    if tool == "phone_brightness":
        if not r.get("verified") or not isinstance(r.get("level"), int):
            return _p("brightness_failed", lang)
        return _p("brightness", lang, level=n(r["level"])) + (_p("brightness_auto_off", lang) if r.get("auto_off") else "")
    if tool == "phone_dialer":
        if r.get("state") == "locked":
            return _p("phone_still_locked", lang)
        return _p("dialer_number" if r.get("number") else "dialer", lang)
    if tool == "phone_call":
        state = r.get("state")
        if state == "calling":
            return _p("calling", lang, name=_callee_name(r, lang))
        return _p({"busy": "call_busy", "locked": "phone_still_locked"}.get(state, "call_not_started"), lang)
    if tool == "phone_end_call":
        return _p({"declined": "declined", "ended": "call_ended", "no_call": "no_call"}.get(r.get("state"),
                                                                                           "call_still_on"), lang)
    if tool == "phone_answer_call":
        return _p({"answered": "answered", "no_call": "no_call", "already_on": "on_a_call"}.get(
            r.get("state"), "answer_failed"), lang)
    if tool == "phone_who_calling":
        if r.get("state") != "ringing":
            return _p("on_a_call" if r.get("state") == "active" else "not_ringing", lang)
        return ring_phrase(r, lang) + ("" if r.get("can_see") else _p("ring_allow", lang))
    if tool == "phone_announce_calls":
        return _p("announce_on" if r.get("on") else "announce_off", lang)
    if tool == "phone_media":
        state, action = r.get("state"), r.get("action", "")
        if action in ("next", "previous") and state != "not_playing":
            return _p("media_" + action, lang)
        return _p(f"media_{state}" if f"media_{state}" in P else
                  "media_still_playing" if action == "pause" else "media_not_started", lang)
    if tool == "phone_flashlight":
        return _p(("torch_on" if r.get("on") else "torch_off") if r.get("verified") else "torch_failed", lang)
    if tool == "phone_find":
        state = r.get("state")
        if state == "offline":
            from .notes import ago

            seen = _p("find_offline_ago", lang, ago=ago(r["ago_s"], lang)) if "ago_s" in r else ""
            return _p("find_offline", lang) + seen + _p("find_offline_try", lang)
        if state == "muted" and not r.get("lit"):
            return _p("find_muted_dark", lang)
        return _p(f"find_{state}" if f"find_{state}" in P else "find_unknown", lang, level=n(r.get("level", 0)))
    if tool == "phone_stop_ringing":
        key = {"stopped": "find_stopped", "not_ringing": "find_not_ringing", "call": "find_call", "offline": "find_stop_offline"}
        return _p(key.get(r.get("state"), "find_stop_unknown"), lang)
    if tool == "phone_alarm":
        key = {"set": "alarm_set", "set_unseen": "alarm_set_unseen", "waiting_for_unlock": "alarm_waiting",
               "locked": "clock_locked"}.get(r.get("state"), "alarm_not_seen")
        return _p(key, lang, time=_clock(r, lang))
    if tool == "phone_timer":
        from ..actions.phrases import duration

        key = {"waiting_for_unlock": "timer_waiting", "locked": "clock_locked"}.get(r.get("state"), "timer_started")
        return _p(key, lang, dur=duration(r.get("minutes", 0), lang))
    if tool == "phone_clock":
        if r.get("state") in ("waiting_for_unlock", "locked"):
            return _p("clock_waiting" if r["state"] == "waiting_for_unlock" else "clock_locked", lang)
        return _p(("clock_change_" if r.get("change") else "clock_") + r.get("tab", "alarms"), lang)
    if tool == "phone_open_app":
        return _p("opening", lang, app=r.get("app", ""))
    if tool == "phone_status":
        if not isinstance(r.get("battery"), int) or r["battery"] < 0:
            return _p("phone_error", lang, error="no battery reading")
        return _p("battery", lang, pct=n(r["battery"]), charging=_p("charging", lang) if r.get("charging") else "")
    if tool == "phone_list_apps":
        names = r.get("apps") or []
        return _p("apps", lang, n=n(len(names)), names=", ".join(names[:5]))
    return _p("phone_error", lang, error="")


def _callee_name(r: dict, lang: str) -> str:
    """The contact's name in the reply's script when one is saved; "that number" for a number."""
    if not r.get("name"):
        return {"te": "ఆ నంబర్", "hi": "उस नंबर"}.get(lang, "that number")
    from ..actions.phrases import _spoken_name

    return _spoken_name(r.get("contact", ""), r.get("names") or [r["name"]], lang)
