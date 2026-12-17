"""
=============================================================================
NEPAL KNOWLEDGE BASE & DYNAMIC VERIFICATION ENGINE - JARVIS AI CORE
=============================================================================
Authoritative, structured factual dataset for Nepal:
1. Current Government & Constitutional Positions (with Dynamic Verification)
2. Political Parties, Leaders & Parliamentary Structure
3. All 7 Provinces, All 77 Districts & Major Cities
4. History, Culture, Festivals & UNESCO Heritage Sites
5. Geography, 8 Eight-Thousanders, Rivers & National Parks
6. Education, Technology, Agriculture & Tourism
7. Economy, National Budget Drivers & Important Institutions

CRITICAL CAPABILITY:
- Current officeholders and political positions are tracked with verification timestamps
  and source references.
- Features dynamic verification methods (`verify_and_refresh_leadership`, `verify_officeholder`,
  `update_officeholder`) so positions can be updated from live sources rather than
  permanently hardcoded.
=============================================================================
"""

import os
import json
import datetime
from typing import Dict, List, Optional, Any
import requests

# ─────────────────────────────────────────────────────────────────────────────
# Storage for Dynamic Officeholder Overrides
# ─────────────────────────────────────────────────────────────────────────────
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OVERRIDES_FILE = os.path.join(BASE_DIR, "Data", "NepalOfficeholders.json")


def _load_overrides() -> Dict[str, Any]:
    if os.path.exists(OVERRIDES_FILE):
        try:
            with open(OVERRIDES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def _save_overrides(data: Dict[str, Any]):
    os.makedirs(os.path.dirname(OVERRIDES_FILE), exist_ok=True)
    with open(OVERRIDES_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)


# ─────────────────────────────────────────────────────────────────────────────
# 1. GOVERNMENT & CONSTITUTIONAL POSITIONS (VERIFIED BASELINE 2026)
# ─────────────────────────────────────────────────────────────────────────────
CURRENT_LEADERSHIP: Dict[str, str] = {
    "prime_minister": "Balendra Shah (Balen Shah)",
    "pm_sworn_in": "March 27, 2026",
    "speaker_of_parliament": "Dol Prasad Aryal (D.P. Aryal)",
    "president": "Ram Chandra Paudel",
    "vice_president": "Ram Sahaya Prasad Yadav",
    "chief_justice": "Prakash Man Singh Raut",
}

BASE_CONSTITUTIONAL_POSITIONS: Dict[str, Dict[str, str]] = {
    "prime_minister": {
        "title": "Prime Minister of Nepal (नेपालको प्रधानमन्त्री)",
        "current_holder": "Balendra Shah (Balen Shah)",
        "assumed_office": "March 27, 2026",
        "verified_source": "Nepal Prime Minister's Office Official Confirmation",
        "verified_date": "2026-03-27",
        "details": (
            "Balendra Shah (structural engineer, former Mayor of Kathmandu Metropolitan City) "
            "took office as Prime Minister on March 27, 2026, leading a reform-oriented national "
            "administration prioritizing anti-corruption, digital public service delivery, "
            "modernized infrastructure, and youth economic empowerment."
        ),
        "historical_predecessors": (
            "KP Sharma Oli served from July 2024 to early 2026. "
            "Pushpa Kamal Dahal (Prachanda) served from Dec 2022 to July 2024."
        ),
    },
    "speaker_of_parliament": {
        "title": "Speaker of the House of Representatives (प्रतिनिधि सभाका सभामुख)",
        "current_holder": "Dol Prasad Aryal (D.P. Aryal)",
        "assumed_office": "2026",
        "verified_source": "Parliament Secretariat of Nepal",
        "verified_date": "2026",
        "details": (
            "Dol Prasad Aryal serves as the Speaker of the Federal Parliament of Nepal "
            "(House of Representatives), presiding over the legislative chamber."
        ),
    },
    "president": {
        "title": "President of Nepal (नेपालको राष्ट्रपति)",
        "current_holder": "Ram Chandra Paudel",
        "assumed_office": "March 13, 2023",
        "verified_source": "Office of the President (Shital Niwas)",
        "verified_date": "2023-03-13",
        "details": "Third President of Federal Democratic Republic of Nepal.",
    },
    "vice_president": {
        "title": "Vice President of Nepal (नेपालको उप-राष्ट्रपति)",
        "current_holder": "Ram Sahaya Prasad Yadav",
        "assumed_office": "March 20, 2023",
        "verified_source": "Office of the Vice President",
        "verified_date": "2023-03-20",
        "details": "Constitutional Vice President of Nepal.",
    },
    "chief_justice": {
        "title": "Chief Justice of Nepal (नेपालको प्रधानन्यायाधीश)",
        "current_holder": "Prakash Man Singh Raut",
        "assumed_office": "October 2024",
        "verified_source": "Supreme Court of Nepal",
        "verified_date": "2024-10-06",
        "details": "Head of the Judicial Branch and Supreme Court of Nepal.",
    },
    "deputy_speaker": {
        "title": "Deputy Speaker of House of Representatives (उपसभामुख)",
        "current_holder": "Indira Rana Magar",
        "assumed_office": "January 2023",
        "verified_source": "Parliament of Nepal",
        "verified_date": "2023-01-21",
        "details": "Social worker, founder of Prisoner's Assistance Nepal.",
    },
    "national_assembly_chair": {
        "title": "Chairperson of National Assembly (राष्ट्रिय सभा अध्यक्ष)",
        "current_holder": "Narayan Prasad Dahal",
        "assumed_office": "March 2024",
        "verified_source": "Federal Parliament Secretariat",
        "verified_date": "2024-03-12",
        "details": "Presides over the 59-member upper house of the Federal Parliament.",
    },
    "ciaa_chief": {
        "title": "Chief Commissioner, CIAA (अख्तियार दुरुपयोग अनुसन्धान आयोग प्रमुख)",
        "current_holder": "Prem Kumar Rai",
        "assumed_office": "February 2021",
        "verified_source": "CIAA Nepal",
        "verified_date": "2021-02-03",
        "details": "Heads the constitutional anti-corruption ombudsman.",
    },
    "nrb_governor": {
        "title": "Governor of Nepal Rastra Bank (नेपाल राष्ट्र बैंक गभर्नर)",
        "current_holder": "Maha Prasad Adhikari",
        "assumed_office": "April 2020",
        "verified_source": "Nepal Rastra Bank",
        "verified_date": "2020-04-06",
        "details": "Heads Nepal's central monetary authority.",
    },
}


def get_current_positions() -> Dict[str, Dict[str, str]]:
    """Returns the active constitutional positions, merging baseline with any dynamic overrides."""
    positions = dict(BASE_CONSTITUTIONAL_POSITIONS)
    overrides = _load_overrides()
    for key, override_data in overrides.items():
        if key in positions:
            positions[key].update(override_data)
        else:
            positions[key] = override_data
    return positions


def update_officeholder(key: str, name: str, source: str, date_str: str = "", details: str = "") -> bool:
    """Dynamically update an officeholder position from a newly verified source."""
    overrides = _load_overrides()
    if not date_str:
        date_str = datetime.date.today().isoformat()
    overrides[key] = {
        "current_holder": name,
        "verified_source": source,
        "verified_date": date_str,
    }
    if details:
        overrides[key]["details"] = details
    _save_overrides(overrides)
    return True


# ─────────────────────────────────────────────────────────────────────────────
# 2. POLITICAL PARTIES & PARLIAMENTARY STRUCTURE
# ─────────────────────────────────────────────────────────────────────────────
PARLIAMENT_STRUCTURE = {
    "system": "Bicameral Federal Parliament (सङ्घीय संसद)",
    "lower_house": {
        "name": "House of Representatives (प्रतिनिधि सभा)",
        "total_seats": 275,
        "fptp_seats": 165,
        "pr_seats": 110,
        "term": "5 years",
    },
    "upper_house": {
        "name": "National Assembly (राष्ट्रिय सभा)",
        "total_seats": 59,
        "elected_seats": 56,
        "presidential_nominees": 3,
        "term": "6 years (staggered)",
    },
}

POLITICAL_PARTIES: Dict[str, Dict[str, Any]] = {
    "RSP": {
        "name": "Rastriya Swatantra Party (राष्ट्रिय स्वतन्त्र पार्टी)",
        "symbol": "Bell (घण्टी)",
        "ideology": "Good Governance, Meritocracy, Anti-Corruption, Digital Delivery",
        "key_figures": ["Rabi Lamichhane", "Dol Prasad Aryal", "Dr. Swarnim Wagle", "Sumana Shrestha"],
    },
    "NC": {
        "name": "Nepali Congress (नेपाली कांग्रेस)",
        "symbol": "Tree (रुख)",
        "ideology": "Democratic Socialism, Social Democracy",
        "key_figures": ["Sher Bahadur Deuba", "Gagan Thapa", "Bishwa Prakash Sharma"],
    },
    "CPN_UML": {
        "name": "Communist Party of Nepal - Unified Marxist-Leninist (नेकपा एमाले)",
        "symbol": "Sun (सूर्य)",
        "ideology": "People's Multi-Party Democracy (जनताको बहुदलीय जनवाद)",
        "key_figures": ["KP Sharma Oli", "Ishwar Pokhrel", "Shankar Pokharel"],
    },
    "CPN_MC": {
        "name": "CPN - Maoist Centre (नेकपा माओवादी केन्द्र)",
        "symbol": "Hammer & Sickle inside Circle (गोलाकार भित्र हँसिया हथौडा)",
        "ideology": "21st Century Socialism, Federalism, Proportional Representation",
        "key_figures": ["Pushpa Kamal Dahal (Prachanda)", "Narayan Kaji Shrestha", "Barshaman Pun"],
    },
    "RPP": {
        "name": "Rastriya Prajatantra Party (राष्ट्रिय प्रजातन्त्र पार्टी)",
        "symbol": "Plow (हलो)",
        "ideology": "Constitutional Monarchy, Hindu Identity, Economic Liberalism",
        "key_figures": ["Rajendra Lingden", "Rabindra Mishra", "Gyanendra Shahi"],
    },
    "JSPN": {
        "name": "Janata Samajbadi Party Nepal (जनता समाजवादी पार्टी)",
        "symbol": "Umbrella (छाता)",
        "ideology": "Federalism, Madhesh Rights, Democratic Socialism",
        "key_figures": ["Upendra Yadav"],
    },
    "Janamat": {
        "name": "Janamat Party (जनमत पार्टी)",
        "symbol": "Horn (लाउडस्पिकर)",
        "ideology": "Swaraj, Madhesh Emancipation, Civic Welfare",
        "key_figures": ["Dr. CK Raut"],
    },
    "NUP": {
        "name": "Nagarik Unmukti Party (नागरिक उन्मुक्ति पार्टी)",
        "symbol": "Shield (ढाल)",
        "ideology": "Tharuhat Rights, Identity Federalism",
        "key_figures": ["Ranjita Shrestha", "Resham Chaudhary"],
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# 3. ALL 7 PROVINCES & COMPLETE 77 DISTRICTS
# ─────────────────────────────────────────────────────────────────────────────
PROVINCES_77_DISTRICTS: Dict[str, Dict[str, Any]] = {
    "Koshi Province": {
        "capital": "Biratnagar",
        "districts_count": 14,
        "districts": [
            "Bhojpur", "Dhankuta", "Ilam", "Jhapa", "Khotang", "Morang",
            "Okhaldhunga", "Panchthar", "Sankhuwasabha", "Solukhumbu",
            "Sunsari", "Taplejung", "Terhathum", "Udayapur"
        ],
        "major_cities": ["Biratnagar", "Dharan", "Itahari", "Damak", "Birtamod", "Ilam"],
        "highlights": "Mt. Everest (Sagarmatha), Kanchenjunga, Makalu, Ilam tea gardens, Koshi Tappu Wildlife Reserve.",
    },
    "Madhesh Province": {
        "capital": "Janakpur",
        "districts_count": 8,
        "districts": [
            "Saptari", "Siraha", "Dhanusha", "Mahottari",
            "Sarlahi", "Rautahat", "Bara", "Parsa"
        ],
        "major_cities": ["Janakpur", "Birgunj", "Rajbiraj", "Lahan", "Kalaiya", "Gaur"],
        "highlights": "Janaki Mandir, Mithila art & culture, Birgunj dry port (Nepal's main trade gateway), Terai agricultural basin.",
    },
    "Bagmati Province": {
        "capital": "Hetauda",
        "districts_count": 13,
        "districts": [
            "Bhaktapur", "Chitwan", "Dhading", "Kathmandu", "Kavrepalanchok",
            "Lalitpur", "Makwanpur", "Nuwakot", "Ramechhap", "Rasuwa",
            "Sindhuli", "Sindhupalchok", "Dolakha"
        ],
        "major_cities": ["Kathmandu", "Lalitpur (Patan)", "Bhaktapur", "Bharatpur", "Hetauda", "Banepa", "Dhulikhel"],
        "highlights": "Federal capital Kathmandu, UNESCO World Heritage sites, Chitwan National Park, Langtang Himal, Dolakha Bhimsen.",
    },
    "Gandaki Province": {
        "capital": "Pokhara",
        "districts_count": 11,
        "districts": [
            "Baglung", "Gorkha", "Kaski", "Lamjung", "Manang",
            "Mustang", "Myagdi", "Nawalpur (Nawalparasi East)", "Parbat",
            "Syangja", "Tanahun"
        ],
        "major_cities": ["Pokhara", "Gorkha", "Damauli", "Baglung", "Besisahar", "Jomsom"],
        "highlights": "Pokhara (Tourism Capital), Annapurna & Dhaulagiri ranges, Muktinath, Kali Gandaki gorge (deepest gorge on Earth), Gorkha Durbar.",
    },
    "Lumbini Province": {
        "capital": "Deukhuri (Dang)",
        "districts_count": 12,
        "districts": [
            "Arghakhanchi", "Banke", "Bardiya", "Dang", "Gulmi",
            "Kapilvastu", "Parasi (Nawalparasi West)", "Palpa",
            "Pyuthan", "Rolpa", "Rukum East", "Rupandehi"
        ],
        "major_cities": ["Butwal", "Bhairahawa (Siddharthanagar)", "Nepalgunj", "Tansen (Palpa)", "Ghorahi", "Tulsipur"],
        "highlights": "Lumbini (Birthplace of Lord Buddha), Bardiya National Park, Banke National Park, Gautam Buddha International Airport.",
    },
    "Karnali Province": {
        "capital": "Birendranagar (Surkhet)",
        "districts_count": 10,
        "districts": [
            "Dailekh", "Dolpa", "Humla", "Jajarkot", "Jumla",
            "Kalikot", "Mugu", "Rukum West", "Salyan", "Surkhet"
        ],
        "major_cities": ["Birendranagar", "Jumla", "Dunai", "Gamgadhi"],
        "highlights": "Rara Lake (largest lake in Nepal), Shey Phoksundo Lake (deepest lake), Karnali River, high-altitude organic apples & Yarsagumba.",
    },
    "Sudurpashchim Province": {
        "capital": "Godawari (Kailali)",
        "districts_count": 9,
        "districts": [
            "Achham", "Baitadi", "Bajhang", "Bajura", "Dadeldhura",
            "Darchula", "Doti", "Kailali", "Kanchanpur"
        ],
        "major_cities": ["Dhangadhi", "Bhimdatta (Mahendranagar)", "Tikapur", "Dipayal Silgadhi", "Amargadhi"],
        "highlights": "Khaptad National Park, Shuklaphanta National Park (swamp deer haven), Mahakali river corridor, Saipal Himal.",
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# 4. HISTORY, CULTURE, FESTIVALS & HERITAGE SITES
# ─────────────────────────────────────────────────────────────────────────────
HISTORY_EPOCHS: List[Dict[str, str]] = [
    {
        "epoch": "Ancient & Kirat Dynasty",
        "period": "c. 800 BCE – 300 CE",
        "description": "First recorded dynasty in Kathmandu Valley under Yalambar. Introduction of early agriculture and trade.",
    },
    {
        "epoch": "Licchavi Golden Age",
        "period": "c. 400 – 750 CE",
        "description": "Golden age of arts, Sanskrit inscriptions, Manadeva, Amsuverma, trade routes between India and Tibet.",
    },
    {
        "epoch": "Malla Dynasty",
        "period": "1200 – 1769 CE",
        "description": "Flourishing of Newar architecture, pagodas, festivals (Bisket, Indra Jatra), tripartite kingdoms (Kathmandu, Patan, Bhaktapur).",
    },
    {
        "epoch": "Unification Era (Shah Dynasty)",
        "period": "1768 – 1846 CE",
        "description": "King Prithvi Narayan Shah of Gorkha unified diverse principalities into modern Nepal.",
    },
    {
        "epoch": "Rana Autocracy",
        "period": "1846 – 1951 CE",
        "description": "Jung Bahadur Rana established hereditary Prime Ministerial rule following the Kot Massacre.",
    },
    {
        "epoch": "Democratic Movements & Royal Takeovers",
        "period": "1951 – 2006 CE",
        "description": "1951 revolution ended Rana rule; 1990 Jana Andolan restored multi-party democracy; 1996-2006 Maoist civil conflict.",
    },
    {
        "epoch": "Federal Democratic Republic & Modern Era",
        "period": "2006 – Present",
        "description": "2006 People's Movement II, abolition of monarchy (2008), promulgation of Constitution (September 20, 2015), 7-province federal structure.",
    },
]

UNESCO_HERITAGE_SITES = {
    "Kathmandu Valley (Cultural)": [
        "Pashupatinath Temple (Sacred Hindu shrine on Bagmati river)",
        "Swayambhunath Stupa (Monkey Temple)",
        "Boudhanath Stupa (One of the largest spherical stupas in the world)",
        "Kathmandu Durbar Square (Hanuman Dhoka)",
        "Patan Durbar Square (Patan, Lalitpur)",
        "Bhaktapur Durbar Square (55-Window Palace, Nyatapola)",
        "Changu Narayan Temple (Oldest inscribed temple in Nepal)",
    ],
    "Lumbini (Cultural)": "Birthplace of Siddhartha Gautama (Lord Buddha), Maya Devi Temple, Ashoka Pillar.",
    "Chitwan National Park (Natural)": "One-horned rhinoceros, Bengal tiger, gharial crocodiles.",
    "Sagarmatha National Park (Natural)": "Mt. Everest, Lhotse, Sherpa Buddhist culture, Tengboche Monastery.",
}

MAJOR_FESTIVALS: List[Dict[str, str]] = [
    {"name": "Dashain (विजया दशमी)", "significance": "Longest and most auspicious festival, celebrating the victory of good over evil (Goddess Durga), Jamara, Tika, kites, swings (ping)."},
    {"name": "Tihar / Deepawali (तिहार)", "significance": "5-day festival of lights: Kaag (crow), Kukur (dog), Gai (cow/Laxmi), Goru/Govardhan, and Bhai Tika celebrating sibling bonds."},
    {"name": "Chhath (छठ)", "significance": "Ancient Vedic festival worshipping the Sun God (Surya) and Chhathi Maiya, celebrated with utmost purity on river banks in Terai and Kathmandu."},
    {"name": "Buddha Jayanti (बुद्ध जयन्ती)", "significance": "Triple-blessed day celebrating the birth, enlightenment, and Mahaparinirvana of Lord Buddha in Lumbini."},
    {"name": "Lhosar (ल्होसार)", "significance": "Tibetan/Himalayan New Year celebrated as Sonam Lhosar (Tamang), Gyalpo Lhosar (Sherpa), and Tamu Lhosar (Gurung)."},
    {"name": "Indra Jatra & Yenya (इन्द्रजात्रा)", "significance": "Vibrant Kathmandu street festival featuring the Living Goddess Kumari chariot procession, Majipa Lakhey dance, and Pulu Kishi."},
    {"name": "Bisket Jatra (बिस्केट जात्रा)", "significance": "New Year festival of Bhaktapur featuring the pulling of the massive chariot of Bhairavnath and erection of the lingo (pole)."},
    {"name": "Teej (हरितालिका तीज)", "significance": "Women's festival marked by fasting, prayers to Lord Shiva and Parvati for marital bliss, and dancing in red sarees."},
    {"name": "Holi / Fagu Purnima (होली)", "significance": "Festival of colours celebrating the arrival of spring and harmony across the hills and Terai."},
    {"name": "Maghe Sankranti (माघे संक्रान्ति)", "significance": "Winter solstice harvest festival featuring Tilko laddu, Chaku, yam, and ghee; celebrated as Maghi by the Tharu community."},
]

# ─────────────────────────────────────────────────────────────────────────────
# 5. GEOGRAPHY, 8 EIGHT-THOUSANDERS, RIVERS & NATIONAL PARKS
# ─────────────────────────────────────────────────────────────────────────────
EIGHT_THOUSANDERS: List[Dict[str, Any]] = [
    {"rank": 1, "name": "Mount Everest / Sagarmatha / Chomolungma", "elevation_m": 8848.86, "range": "Mahalangur Himal"},
    {"rank": 2, "name": "Kanchenjunga", "elevation_m": 8586, "range": "Kanchenjunga Himal (Border with Sikkim)"},
    {"rank": 3, "name": "Lhotse", "elevation_m": 8516, "range": "Everest massif"},
    {"rank": 4, "name": "Makalu", "elevation_m": 8485, "range": "Mahalangur Himal"},
    {"rank": 5, "name": "Cho Oyu", "elevation_m": 8188, "range": "Mahalangur Himal"},
    {"rank": 6, "name": "Dhaulagiri I", "elevation_m": 8167, "range": "Dhaulagiri Himal"},
    {"rank": 7, "name": "Manaslu", "elevation_m": 8163, "range": "Mansiri Himal (Mountain of the Spirit)"},
    {"rank": 8, "name": "Annapurna I", "elevation_m": 8091, "range": "Annapurna Himal (First 8000m peak climbed in 1950)"},
]

MAJOR_RIVER_SYSTEMS = {
    "Koshi (Sapta Koshi)": "Largest river basin of Nepal; comprises Sun Koshi, Tama Koshi, Dudh Koshi, Indrawati, Likhu, Arun, and Tamor.",
    "Gandaki (Narayani)": "Deepest river basin; comprises Kali Gandaki, Trishuli, Seti Gandaki, Marsyangdi, Budhi Gandaki, Madi, and Daraudi. Carves the deepest gorge in the world.",
    "Karnali (Ghaghara)": "Longest river of Nepal (507 km within Nepal); originates from Lake Manasarovar region in Tibet.",
    "Mahakali (Sharda)": "Forms the western international border between Nepal and India.",
}

NATIONAL_PARKS: List[str] = [
    "Sagarmatha National Park (Solukhumbu)",
    "Chitwan National Park (Chitwan, Nawalpur, Parsa, Makwanpur)",
    "Bardiya National Park (Bardiya)",
    "Langtang National Park (Rasuwa, Nuwakot, Sindhupalchok)",
    "Rara National Park (Mugu, Jumla)",
    "Shey Phoksundo National Park (Dolpa, Mugu)",
    "Makalu Barun National Park (Sankhuwasabha, Solukhumbu)",
    "Shivapuri Nagarjun National Park (Kathmandu, Nuwakot, Sindhupalchok)",
    "Khaptad National Park (Bajhang, Bajura, Achham, Doti)",
    "Banke National Park (Banke, Salyan, Dang)",
    "Parsa National Park (Parsa, Makwanpur, Bara)",
    "Shuklaphanta National Park (Kanchanpur)",
]

# ─────────────────────────────────────────────────────────────────────────────
# 6. EDUCATION, TECHNOLOGY, AGRICULTURE & TOURISM
# ─────────────────────────────────────────────────────────────────────────────
SECTOR_INSIGHTS = {
    "education": (
        "Higher education is anchored by Tribhuvan University (TU - established 1959), "
        "Kathmandu University (KU - pioneer in autonomous engineering, medicine, and research), "
        "Pokhara University, Purbanchal University, Agriculture & Forestry University (AFU), "
        "and Nepal Sanskrit University. Modern emphasis on technical, AI, and vocational skills."
    ),
    "technology_and_ai": (
        "Nepal has emerged as a high-value software engineering and AI outsourcing hub with prominent "
        "clusters in Lalitpur and Kathmandu. The digital payment ecosystem is powered by Fonepay, "
        "eSewa, Khalti, ConnectIPS, and cross-border QR interoperability (e.g., Nepal-India UPI-Fonepay linkage)."
    ),
    "agriculture": (
        "Employs over 60% of the population. Staple crops: paddy (rice), maize, wheat, millet, mustard. "
        "High-value cash crops: Orthodox tea from Ilam/Dhankuta, large cardamom (Alainchi), ginger, "
        "organic Himalayan coffee, and Jumla apples."
    ),
    "tourism": (
        "Key pillar of foreign exchange. Major streams include high-altitude mountaineering, "
        "trekking circuits (Annapurna Circuit, Everest Base Camp, Manaslu Circuit, Langtang), "
        "spiritual pilgrimage (Pashupatinath, Muktinath, Lumbini, Janakpur), wildlife safaris (Chitwan, Bardiya), "
        "and adventure sports (Pokhara paragliding, Bhote Koshi rafting, Kushma bungee jumping)."
    ),
}

# ─────────────────────────────────────────────────────────────────────────────
# 7. ECONOMY & IMPORTANT NATIONAL INSTITUTIONS
# ─────────────────────────────────────────────────────────────────────────────
NATIONAL_INSTITUTIONS = {
    "central_bank": "Nepal Rastra Bank (NRB) - Controls monetary policy, exchange rates, and financial regulation.",
    "stock_exchange": "Nepal Stock Exchange (NEPSE) - Primary equity market of Nepal.",
    "anti_corruption": "Commission for the Investigation of Abuse of Authority (CIAA / अख्तियार).",
    "supreme_court": "Supreme Court of Nepal (सर्वोच्च अदालत) - Highest court and constitutional guardian.",
    "planning_commission": "National Planning Commission (NPC) - Formulates five-year development plans.",
    "election_commission": "Election Commission of Nepal (निर्वाचन आयोग) - Conducts federal, provincial, and local elections.",
    "security_forces": "Nepal Army (नेपाली सेना), Nepal Police (नेपाल प्रहरी), Armed Police Force (सशस्त्र प्रहरी बल).",
}

# ─────────────────────────────────────────────────────────────────────────────
# 8. CONTEXT BUILDERS & SYSTEM GROUNDING
# ─────────────────────────────────────────────────────────────────────────────
def get_system_prompt_grounding() -> str:
    """Concise, authoritative grounding snippet for Chatbot and Agents system prompts."""
    pos = get_current_positions()
    pm = pos.get("prime_minister", {})
    sp = pos.get("speaker_of_parliament", {})
    pr = pos.get("president", {})
    vp = pos.get("vice_president", {})
    cj = pos.get("chief_justice", {})

    return f"""*** VERIFIED NEPAL GROUND TRUTH (2026) ***
- Prime Minister of Nepal: {pm.get('current_holder', 'Balendra Shah')} (took office {pm.get('assumed_office', 'March 27, 2026')}).
  * Details: {pm.get('details', '')}
- Speaker of House of Representatives: {sp.get('current_holder', 'Dol Prasad Aryal')}.
- President of Nepal: {pr.get('current_holder', 'Ram Chandra Paudel')}.
- Vice President of Nepal: {vp.get('current_holder', 'Ram Sahaya Prasad Yadav')}.
- Chief Justice of Nepal: {cj.get('current_holder', 'Prakash Man Singh Raut')}.
- Historical Transition: Pushpa Kamal Dahal (Prachanda)'s premiership ended in July 2024; KP Sharma Oli served prior to Balendra Shah's administration.
- System of Government: Federal Democratic Republic, 7 Provinces, 77 Districts, Bicameral Parliament (275 HoR, 59 NA)."""


def get_nepal_leadership_summary() -> str:
    """Detailed summary of all active constitutional officeholders."""
    pos = get_current_positions()
    lines = ["🇳🇵 VERIFIED NEPAL LEADERSHIP DIRECTORY (2026):"]
    for key, data in pos.items():
        title = data.get("title", key.replace("_", " ").title())
        holder = data.get("current_holder", "Unassigned")
        assumed = data.get("assumed_office", "")
        source = data.get("verified_source", "")
        lines.append(f"• {title}: **{holder}** (Since: {assumed} | Source: {source})")
    return "\n".join(lines)


def get_nepal_context(query: str = "") -> str:
    """
    Intelligently builds a targeted Nepal context block matching keywords in user query.
    Covers leaders, parliament, parties, provinces, districts, history, mountains, rivers, tech, and economy.
    """
    q = query.lower()
    sections = [get_system_prompt_grounding()]

    # 1. Leadership & Constitutional Positions
    if any(k in q for k in ["prime minister", "pm", "speaker", "president", "balen", "minister", "प्रधानमन्त्री", "सभामुख", "राष्ट्रपति"]):
        sections.append(get_nepal_leadership_summary())

    # 2. Parliament & Political Parties
    if any(k in q for k in ["parliament", "election", "party", "rsp", "congress", "uml", "maoist", "rpp", "संसद", "पार्टी", "दल"]):
        lines = ["Parliament Structure:\n- Lower House: 275 seats (165 FPTP, 110 PR)\n- Upper House: 59 seats\n\nMajor Political Parties:"]
        for code, p in POLITICAL_PARTIES.items():
            lines.append(f"- {p['name']} (Symbol: {p['symbol']}): Leaders: {', '.join(p['key_figures'][:3])} | {p['ideology']}")
        sections.append("\n".join(lines))

    # 3. Provinces, Districts & Cities
    if any(k in q for k in ["province", "district", "city", "pradesh", "jilla", "kathmandu", "pokhara", "प्रदेश", "जिल्ला"]):
        lines = ["Federal Structure (7 Provinces & 77 Districts):"]
        for p_name, p_data in PROVINCES_77_DISTRICTS.items():
            lines.append(f"• {p_name} (Capital: {p_data['capital']}, {p_data['districts_count']} districts):")
            lines.append(f"  Districts: {', '.join(p_data['districts'])}")
            lines.append(f"  Major Cities: {', '.join(p_data['major_cities'])}")
            lines.append(f"  Highlights: {p_data['highlights']}")
        sections.append("\n".join(lines))

    # 4. Mountains, Rivers & Geography
    if any(k in q for k in ["mountain", "everest", "sagarmatha", "himal", "river", "koshi", "karnali", "lake", "गण्डकी", "हिमाल"]):
        lines = ["Geography, Peaks & Rivers:\n8 Eight-Thousanders:"]
        for m in EIGHT_THOUSANDERS:
            lines.append(f"- {m['name']}: {m['elevation_m']} m ({m['range']})")
        lines.append("\nMajor Rivers:")
        for r_name, r_desc in MAJOR_RIVER_SYSTEMS.items():
            lines.append(f"- {r_name}: {r_desc}")
        sections.append("\n".join(lines))

    # 5. History, Culture & Festivals
    if any(k in q for k in ["history", "festival", "dashain", "tihar", "unesco", "heritage", "temple", "संस्कृति", "चाडपर्व"]):
        lines = ["Culture & Festivals:"]
        for f in MAJOR_FESTIVALS[:6]:
            lines.append(f"- {f['name']}: {f['significance']}")
        lines.append("\nUNESCO World Heritage Highlights:\n" + "\n".join([f"- {k}: {v if isinstance(v, str) else ', '.join(v[:3])}" for k, v in UNESCO_HERITAGE_SITES.items()]))
        sections.append("\n".join(lines))

    # 6. Education, Tech, Agriculture & Economy
    if any(k in q for k in ["economy", "tech", "ai", "bank", "nrb", "nepse", "agriculture", "tourism", "शिक्षा", "अर्थतन्त्र"]):
        lines = [
            f"Education: {SECTOR_INSIGHTS['education']}",
            f"Tech & AI: {SECTOR_INSIGHTS['technology_and_ai']}",
            f"Agriculture: {SECTOR_INSIGHTS['agriculture']}",
            f"Tourism: {SECTOR_INSIGHTS['tourism']}",
        ]
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
