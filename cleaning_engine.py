from __future__ import annotations

import re
from typing import Optional

_TEXT_TRANSLATIONS = str.maketrans({
    "（": "(",
    "）": ")",
    "【": "[",
    "】": "]",
    "“": '"',
    "”": '"',
    "‘": "'",
    "’": "'",
    "，": ",",
    "。": ".",
    "：": ":",
    "；": ";",
    "＆": "&",
    "－": "-",
    "—": "-",
    "–": "-",
    "\u00a0": " ",
})

_WHITESPACE_RE = re.compile(r"\s+")
_ENTITY_KEY_RE = re.compile(r"[^a-z0-9\u4e00-\u9fff]+")

_LAW_FIRM_ALIASES = {
    "gbc": "GBC",
    "greerburnscrain": "GBC",
    "hsp": "HSP",
    "hughessocolpiers": "HSP",
    "hughessocolpiersresnickdym": "HSP",
    "hughessocolpiersresnickdymltd": "HSP",
    "smg": "SMG",
    "stephenmgaffigan": "SMG",
    "stephenmgaffiganpa": "SMG",
    "stpehenmgaffiganpa": "SMG",
    "keith": "Keith",
    "keithferenceassociatesllc": "Keith",
    "tme": "TME",
    "tmelawpc": "TME",
    "bayramoglulaw": "Bayramoglu Law Offices",
    "bayramoglulawofficesllc": "Bayramoglu Law Offices",
    "concordsage": "Concord & Sage",
    "sullivancarterllp": "Sullivan & Carter",
    "whitewood": "Whitewood Law",
    "whitewoodlaw": "Whitewood Law",
    "whitewoodlawpllc": "Whitewood Law",
    "yklaw": "YK Law",
    "yklawllp": "YK Law",
    "youngzeal": "YoungZeal",
    "youngzealllp": "YoungZeal",
    "sriplaw": "SRIPLAW",
    "sriplawpa": "SRIPLAW",
    "yunting": "Yunting Law",
    "yuntinglaw": "Yunting Law",
    "yuntinglawfirm": "Yunting Law",
    "云亭": "Yunting Law",
    "云亭律所": "Yunting Law",
}

_PLAINTIFF_ALIASES = {
    "nbcuniversalmediallc": "NBCUniversal Media, LLC",
    "casiocomputercoltd": "Casio Computer Co., Ltd.",
}


def normalize_text(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    text = str(value).translate(_TEXT_TRANSLATIONS).strip()
    text = _WHITESPACE_RE.sub(" ", text)
    return text or None


def _entity_key(value: str) -> str:
    return _ENTITY_KEY_RE.sub("", value.casefold())


def normalize_law_firm(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None

    normalized = text.replace("律所", "").strip() or text
    key = _entity_key(normalized)
    return _LAW_FIRM_ALIASES.get(key, normalized)


def normalize_plaintiff(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None
    key = _entity_key(text)
    return _PLAINTIFF_ALIASES.get(key, text)


# --- Brand cleaning (local rules, NO LLM) ---

_CORPORATE_SUFFIXES_RE = re.compile(
    r",?\s*\b(LLC|Inc\.?|Corp\.?|Co\.?\s*,?\s*Ltd\.?|Limited|L\.?P\.?|GmbH|S\.A\.|PLC|PLLC|LLP)\b\.?\s*$",
    re.IGNORECASE,
)

_LAWSUIT_JUNK_RE = re.compile(
    r"\s*(V\.?\s+the\s+Partnerships.*|V\.?\s+Does?\s+\d.*|"
    r"Identified\s+On\s+Schedule\s+A.*|"
    r"et\s+al\.?|v\.\s+.*|V\.\s+The\s+.*)\s*$",
    re.IGNORECASE,
)

_CHINESE_SUFFIX_RE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9&\s\.\-\']+?)\s*[\u4e00-\u9fff].*$"
)
_CHINESE_PREFIX_RE = re.compile(
    r"^[\u4e00-\u9fff\s《》\u3000]+\s*([A-Za-z][A-Za-z0-9&\s\.\-\']+)$"
)

_BRAND_ALIASES = {
    # --- Standard aliases ---
    "nbcuniversalmediallc": "NBCUniversal",
    "casiocomputercoltd": "Casio",
    "casio": "Casio",
    "hyundaimotorcompany": "Hyundai",
    "hyundai": "Hyundai",
    "robertboschgmbh": "BOSCH",
    "robertboschllc": "BOSCH",
    "bosch": "BOSCH",
    "fearofgodllc": "Fear of God",
    "fearofgod": "Fear of God",
    "kellytoysholdingsllc": "Squishmallows",
    "nike": "Nike",
    "nikeinc": "Nike",
    "adidas": "Adidas",
    "adidasag": "Adidas",
    "louisvuitton": "Louis Vuitton",
    "chanel": "Chanel",
    "chanelinc": "Chanel",
    "gucci": "Gucci",
    "gucciamericainc": "Gucci",
    "stussy": "Stussy",
    "stussyinc": "Stussy",
    "harleydavidson": "Harley-Davidson",
    "harleydavidsonmotorcompany": "Harley-Davidson",
    "cartier": "Cartier",
    "rayban": "Ray-Ban",
    "ugg": "UGG",
    "deckersoutdoorcorporation": "UGG",
    "skechers": "Skechers",
    "skechersusainc": "Skechers",
    "stanley": "Stanley",
    "yeti": "YETI",
    "crocs": "Crocs",
    "crocsinc": "Crocs",
    # --- Chinese-only brand name mappings ---
    "大众集团系列": "Volkswagen Group",
    "小猪佩奇和蒙面睡衣侠": "Peppa Pig & PJ Masks",
    "不爽猫": "Grumpy Cat",
    "李维斯": "Levi's",
    "博柏利": "Burberry",
    "施华洛世奇": "Swarovski",
    "汪汪队立大功": "PAW Patrol",
    "匡威": "Converse",
    "美国通用汽车": "General Motors",
    "匿名起诉": "Anonymous Plaintiff",
    "现代汽车": "Hyundai",
    # --- Mixed Chinese+English cleanup ---
    "通用汽车别克雪弗兰凯迪拉克gmc等": "General Motors",
    "美国通用汽车别克凯迪拉克雪弗兰gmc等": "General Motors",
    "小黄人速度与激情et外星人大白鲨": "NBCUniversal (Minions/F&F/E.T./Jaws)",
    "美国职业体育联盟nbanlbnhlnfl": "NBA/MLB/NHL/NFL",
    "美国职业体育联盟nbamlbnhlnfl": "NBA/MLB/NHL/NFL",
    "bigfoot4x4inc大脚怪车": "Bigfoot 4X4",
    "花生漫画peanuts史努比snoopy": "Peanuts/Snoopy",
    "raybanoakleycosta雷朋欧克利咖世家": "Ray-Ban/Oakley/Costa",
    "雷朋欧克利raybanoakley": "Ray-Ban/Oakley",
    "thenewyorker杂志": "The New Yorker",
    "马克雅可布marcjacobs": "Marc Jacobs",
    "戴森dyson电池专利": "Dyson",
    "macmiller迈克米勒": "Mac Miller",
    "deckersoutdoorcorporation戴克斯户外": "Deckers (UGG)",
    "despicableme神偷奶爸等环球电影": "NBCUniversal (Despicable Me)",
    "小黄人速度与激情et外星人大白鲨": "NBCUniversal",
    "怪物史莱克魔发精灵驯龙高手功夫熊猫": "DreamWorks",
    "markmarko陶瓷": "Mark Marko",
    "说唱歌手艾斯库伯icecube": "Ice Cube",
    "bebrick积木熊": "BE@RBRICK",
    "milipopmrtreup商标": "MILIPOP/MRTREUP",
    "轻型钢头劳保鞋zhihuawu": "Zhihua Wu",
    "涅槃乐队": "Nirvana",
    "玛莎和熊": "Masha and the Bear",
    "戴森": "Dyson",
    "托特纳姆热刺足球俱乐部": "Tottenham Hotspur",
    "环球音乐集团": "Universal Music Group",
    "比基尼版权": "Bikini Copyright",
    "匿名专利": "Anonymous Patent",
    "匿名版权": "Anonymous Copyright",
    # --- AI-generated product/brand name mappings (172 entries) ---
    "360旋转拍照设备": "Marvel Technology",
    "360自动旋转拍照亭": "Chengdu Tops Technology",
    "3合1无线折叠充电器": "Juyuan Precision Technology",
    "g形无线充电氛围灯": "Functional Government Initiative",
    "q版动物插画": "Cartoon Animal Illustrations",
    "t形橡胶表带": "T-Shape Rubber Strap",
    "x射线植物摄影作品": "X-ray Plant Photography",
    "行业首例手电筒的照明": "Leyuzhen Technology",
    "三体长相思多部剧集及综艺": "Tencent Penguin Film",
    "不锈钢多功能帐篷炉": "Patent Holder (Sealed)",
    "世嘉游戏公司": "SEGA",
    "人体工学腰枕": "Ergonomic Lumbar Pillow",
    "企鹅蒸蛋器钥匙收纳小象沥水器": "Peleg Design",
    "会跳舞的仙人掌毛绒玩具": "Dancing Cactus",
    "伸缩收纳架": "Telescopic Storage Rack",
    "便携式充气帐篷": "Portable Inflatable Tent",
    "便携式充电喷雾瓶": "Genie-S International",
    "便携式播放器专利": "Patent Holder (Sealed)",
    "便携式男性小便器": "Portable Male Urinal",
    "便携风扇": "Jisu Technology",
    "假睫毛延长专利": "Lashify",
    "储物架专利": "Storage Rack Patent",
    "儿童脚踝跳球": "Ankle Skip Ball",
    "充电器插头专利": "VoltStar Technologies",
    "全身发光镜": "Bling Mirror",
    "具有减震功能的牵引装置": "Shock Absorbing Traction Device",
    "冷风机专利": "Air Cooler Patent",
    "几何图形线条和色彩设计版权维权来势汹汹": "Geometric Design Copyright",
    "几何形波西米亚风灯版权": "Kei & Chris",
    "初音未来": "Hatsune Miku",
    "刻度棒适配器组件": "Scale Rod Adapter Kit",
    "加湿器": "Humidifier Patent",
    "加速陈酿桶": "Thousand Oaks Barrel Co.",
    "化妆电动清洁器说明书版权": "Electric Makeup Cleaner Manual",
    "化妆镜": "JianYuanDa Mirror Technology",
    "化妆镜发光装置": "Roadway Retail",
    "匿名商标": "SK, LLC",
    "匿名案件": "SP, LLC",
    "匿名版权画": "Anonymous Copyright Art",
    "匿名运动鞋外观专利及商标维权": "Anonymous Sneaker Patent",
    "发光二极管驱动系统": "Tianli New Tech",
    "可伸缩抽屉": "HK Sanli Trading",
    "可折叠宠物浴盆": "Foldable Pet Tub",
    "可调节抽屉隔板": "SpaceAid",
    "可调节自行车壁挂架": "Adjustable Bike Wall Mount",
    "各类镜子专利": "Mirror Patent Collection",
    "吸尘器支架": "Jiashi Display Products",
    "哥斯拉大战金刚": "Godzilla vs. Kong (Legendary Pictures)",
    "商标匿名案件": "NVA",
    "园艺照明与通风装置及设备": "Kappa AgTech",
    "国人卖家枕头颈枕": "Pillow/Neck Pillow",
    "圣诞梯灯": "Patent Holder (Sealed)",
    "塑料袋收纳盒": "Plastic Bag Organizer",
    "墙壁赛车玩具车": "Wall Racer Toy Car",
    "壁挂式电暖器": "Liqi Electrical Appliances",
    "外星人充气服": "Alien Inflatable Costume",
    "多功能梳妆台": "Multi-function Vanity",
    "多国电源转换装置带过载保护": "Best Travel Electronics",
    "大运河肥皂商标": "Grand Canal Soap",
    "夹式风扇专利": "Aoyun Technology",
    "女士泳衣版权": "Women's Swimwear Design",
    "字母版权": "Letter Design Copyright",
    "宠物攀爬帐篷": "Pet Climbing Tent",
    "宠物汽车座椅设计专利": "Pet Car Seat Patent",
    "密封专利": "Sealed Patent",
    "密封版权": "Sealed Copyright",
    "小黄鸭针织玩偶": "Yellow Duck Crochet Doll",
    "尚官毛巾": "Shangguan Towel",
    "屏风外观专利": "Room Divider Patent",
    "山茶花": "Camellia",
    "带孔调料瓶盖专利": "Spice Cap Patent",
    "带摄像头的鸟类喂食器": "Netvue",
    "带有负载检测电路的壁式插座": "Electrasense Technologies",
    "帽子扬声器": "Audiowear Technology",
    "引体向上训练器": "Pull-up Trainer",
    "彩色珐琅别针": "Atelier Eumori",
    "急救窒息装置": "Anti-Choking Device",
    "恐龙毛绒玩具版权": "Dinosaur Plush Copyright",
    "户外藤灯": "Jiayi Lighting",
    "户外防水灯泡": "Guanyi Light-Decoration",
    "手工钟表版权": "CLOCK9NINE",
    "手持式管道疏通器": "Imagination Products",
    "打地鼠玩具": "Whack-A-Mole Toy",
    "折叠推车和植物展示架": "Folding Cart & Plant Stand",
    "折叠风扇专利": "Jisu Technology",
    "抽象的蓝色和米色的花版权": "Abstract Floral Art",
    "拉屎的狗": "Pooping Dog Figurine",
    "挂脖式风扇发明专利": "Jisu Technology",
    "指环手机支架专利": "Raynara",
    "插座盖专利": "Outlet Cover Patent",
    "摄影版权": "Eva's Photography",
    "摩托罗拉联想": "Motorola/Lenovo",
    "方形磁性玩具": "Laltitude",
    "旅行收纳盒": "Maple and Lark",
    "旋转饰品展示架": "Rotating Jewelry Display",
    "星条旗版权画": "Stars and Stripes Copyright",
    "星际迷航": "Star Trek",
    "月球投影灯": "Moon Projector Lamp",
    "架子支架": "Shelf Bracket",
    "桶装水瓶盖外观专利": "Water Jug Cap Patent",
    "椅子脚套专利": "Chair Leg Cover Patent",
    "水晶台灯及现代台灯": "Yanrui Trading",
    "水杯包专利": "Water Bottle Bag",
    "水龙头套装": "Faucet Kit",
    "汽车储物托盘整理系统": "Maodouya Automotive",
    "治愈花朵插画": "Healing Flower Illustration",
    "洗鞋袋": "Shoe Wash Bag",
    "洞洞鞋鞋灯": "Crocs Light Patent",
    "浆板饮料架": "Floatsup",
    "浴室和门版权": "Bathroom & Door Art",
    "浴室收纳袋": "Bathroom Organizer",
    "清洁刷专利": "Jianjia Household Products",
    "火烈鸟套圈玩具": "Flamingo Ring Toss",
    "灰金绿色大理石图片": "Abstract Floral Art",
    "热转印打印机支架": "Langyan Agel E-Commerce",
    "照相亭": "Cometo Technology",
    "爱心烛台": "Heart Candle Holder",
    "版权": "Copyright Case",
    "狗狗磨牙棒": "Pawesome Pet Products",
    "独角兽瓶": "Chubby Gorilla",
    "电动汽车充电适配器": "Dropcases",
    "电磁屏蔽材料": "Switch Project",
    "电脑包专利": "Laptop Bag Patent",
    "电车配件小型充电适配器": "Dropcases",
    "益智玩具专利": "Educational Toy Patent",
    "矫正带专利": "Pranash Technology",
    "硅胶缝隙添抹工具": "Innovatco",
    "硅胶静音桌脚套": "Silicone Chair Leg Cover",
    "磁吸手机壳专利": "Magnetic Phone Case Patent",
    "磁性连接器及数据线": "Ke Xiu Technology",
    "福特汽车": "Ford",
    "科学实验浴室玩具": "Science Bath Toy",
    "积极的土豆版权": "Positive Potato Copyright",
    "移动空调套件": "Portable AC Kit",
    "纪梵希": "Givenchy",
    "经络图版权": "Meridian Chart Copyright",
    "绳梯装饰灯专利": "Rope Ladder Light Patent",
    "缝纫机配件": "Andingsheng Trading",
    "美妆服饰鞋包珠宝首饰及日化用品等": "Luckymogo Technology",
    "美妆摄影照片版权": "Beauty Photo Copyright",
    "肥皂沥水架专利": "Soap Dish Patent",
    "腕带激光治疗仪": "Wrist Laser Therapy",
    "自动吸烟器": "Peishi Advertising Media",
    "舞蹈摄影作品": "Dance Photography",
    "芭比娃娃又来了2025第五案卖家朋友请注意": "Barbie (Mattel)",
    "落水管延长器专利": "Ruichenxi Technology",
    "蓝牙耳机充电盒": "Bluetooth Earphone Case",
    "藤灯专利": "Jiayi Lighting",
    "藤灯发明专利": "Jiayi Lighting",
    "蜜蜂蜡家具抛光剂": "Beeswax Furniture Polish",
    "蜡烛取暖灯": "Candle Warmer Lamp",
    "蝴蝶宝石版权画": "Butterfly Gem Art",
    "赛车水杯图案设计版权": "Racing Cup Design",
    "足疗盆发明专利": "Foot Spa Patent",
    "车顶行李架专利": "Roof Rack Patent",
    "运动抽绳背包专利": "Drawstring Bag Patent",
    "运动鞋商标侵权": "Sneaker Trademark",
    "金属冲剪钻头附件": "Shunhechuanmei",
    "金色花卉图案版权": "Gold Floral Pattern Art",
    "锁匠服务": "Yellow Pages Photos",
    "门铰调节扳手专利": "Door Hinge Adjustment Wrench",
    "防打结梳子专利": "Anti-Tangle Comb Patent",
    "防水防碎灯串": "Guanyi Light-Decoration",
    "陶瓷发光仙人掌": "Brush Strokes Pottery",
    "零食收纳盒": "Snack Storage Box",
    "音箱收纳包专利": "Dalianpin Technology",
    "香皂袋": "Kitsch",
    "骨传导耳机": "Bone Conduction Headphone",
    "高尔夫套装": "TaylorMade Golf",
    "鸡尾酒泡泡机": "C.J. LTD",
    "麻将图案": "Mahjong Pattern",
    "鼻腔扩张器系统": "Intake Breathing Technology",
}


def normalize_brand(value: Optional[str]) -> Optional[str]:
    """Clean brand name to show original (English) brand name only."""
    text = normalize_text(value)
    if not text:
        return None

    # Try alias first (exact match on cleaned key)
    key = _entity_key(text)
    if key in _BRAND_ALIASES:
        return _BRAND_ALIASES[key]

    cleaned = text

    # Remove lawsuit junk from end
    cleaned = _LAWSUIT_JUNK_RE.sub("", cleaned).strip()

    # Remove corporate suffixes
    cleaned = _CORPORATE_SUFFIXES_RE.sub("", cleaned).strip()

    # Remove 《》 book title marks
    cleaned = re.sub(r'[《》]', '', cleaned).strip()

    # Extract English brand name from mixed text
    # Pattern 1: "English 中文描述" -> keep English
    m = _CHINESE_SUFFIX_RE.match(cleaned)
    if m:
        english_part = m.group(1).strip()
        if len(english_part) >= 2:
            cleaned = english_part
    else:
        # Pattern 2: "中文描述 English" -> keep English
        m2 = _CHINESE_PREFIX_RE.match(cleaned)
        if m2:
            english_part = m2.group(1).strip()
            if len(english_part) >= 2:
                cleaned = english_part
        else:
            # Pattern 3: "中文 English 中文" -> extract English
            m3 = re.search(r'[\u4e00-\u9fff]\s+([A-Za-z][A-Za-z0-9\s&\.\-\']{2,}?)\s*[\u4e00-\u9fff]', cleaned)
            if m3:
                cleaned = m3.group(1).strip()
            else:
                # Pattern 4: "English/中文" or "中文/English" with separator
                m4 = re.match(r'^(.+?)\s*[/,，、]\s*(.+)$', cleaned)
                if m4:
                    part1, part2 = m4.group(1).strip(), m4.group(2).strip()
                    has_en1 = bool(re.search(r'[A-Za-z]', part1))
                    has_en2 = bool(re.search(r'[A-Za-z]', part2))
                    has_cn1 = bool(re.search(r'[\u4e00-\u9fff]', part1))
                    has_cn2 = bool(re.search(r'[\u4e00-\u9fff]', part2))
                    # Prefer the English-only part
                    if has_en1 and not has_cn1:
                        cleaned = part1
                    elif has_en2 and not has_cn2:
                        cleaned = part2

    # Final: remove remaining Chinese chars if English exists
    if re.search(r'[A-Za-z]', cleaned) and re.search(r'[\u4e00-\u9fff]', cleaned):
        # Has both English and Chinese - strip Chinese
        english_only = re.sub(r'[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]+', ' ', cleaned).strip()
        if len(english_only) >= 2:
            cleaned = english_only

    # Cleanup
    cleaned = re.sub(r'\s+', ' ', cleaned).strip(" ,.-/、")
    return cleaned or text


# --- Court / State normalization ---

_COURT_TO_STATE = {
    "ilnd": "IL", "illinois northern": "IL", "伊利诺伊州北区": "IL",
    "伊利诺伊州北区法院": "IL", "northern district of illinois": "IL",
    "flsd": "FL", "florida southern": "FL", "佛罗里达州南区": "FL",
    "佛罗里达州南区法院": "FL", "southern district of florida": "FL",
    "nysd": "NY", "new york southern": "NY", "纽约州南区": "NY",
    "纽约南区法院": "NY", "southern district of new york": "NY",
    "cacd": "CA", "california central": "CA", "加州中区": "CA",
    "central district of california": "CA",
    "txnd": "TX", "texas northern": "TX", "德州北区": "TX",
    "northern district of texas": "TX",
    "njd": "NJ", "new jersey": "NJ", "新泽西": "NJ",
    "district of new jersey": "NJ",
    "vaed": "VA", "virginia eastern": "VA", "弗吉尼亚东区": "VA",
    "eastern district of virginia": "VA",
    "paed": "PA", "pennsylvania eastern": "PA",
    "eastern district of pennsylvania": "PA",
}

_COURT_NAME_MAP = {
    "伊利诺伊州北区法院": "Northern District of Illinois",
    "佛罗里达州南区法院": "Southern District of Florida",
    "纽约南区法院": "Southern District of New York",
    "纽约州南区法院": "Southern District of New York",
    "加州中区法院": "Central District of California",
    "德州北区法院": "Northern District of Texas",
}


def normalize_court(value: Optional[str]) -> Optional[str]:
    text = normalize_text(value)
    if not text:
        return None
    return _COURT_NAME_MAP.get(text, text)


def normalize_state(value: Optional[str], court: Optional[str] = None) -> Optional[str]:
    """Extract state from explicit value or infer from court name."""
    text = normalize_text(value)
    if text and len(text) == 2 and text.isalpha():
        return text.upper()
    if text:
        key = text.casefold().strip()
        if key in _COURT_TO_STATE:
            return _COURT_TO_STATE[key]

    if court:
        court_lower = court.casefold().strip()
        for pattern, state in _COURT_TO_STATE.items():
            if pattern in court_lower:
                return state
    return text
