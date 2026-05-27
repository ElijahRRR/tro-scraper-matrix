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
    "q版动物插画": "Q版动物插画",
    "t形橡胶表带": "T-Shape Rubber Strap",
    "x射线植物摄影作品": "X射线植物摄影作品",
    "行业首例手电筒的照明": "Leyuzhen Technology",
    "三体长相思多部剧集及综艺": "Tencent Penguin Film",
    "不锈钢多功能帐篷炉": "密封专利/版权",
    "世嘉游戏公司": "SEGA",
    "人体工学腰枕": "Ergonomic Lumbar Pillow",
    "企鹅蒸蛋器钥匙收纳小象沥水器": "Peleg Design",
    "会跳舞的仙人掌毛绒玩具": "Dancing Cactus",
    "伸缩收纳架": "伸缩收纳架",
    "便携式充气帐篷": "便携式充气帐篷",
    "便携式充电喷雾瓶": "Genie-S International",
    "便携式播放器专利": "密封专利/版权",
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
    "刻度棒适配器组件": "刻度棒适配器组件",
    "加湿器": "Humidifier Patent",
    "加速陈酿桶": "Thousand Oaks Barrel Co.",
    "化妆电动清洁器说明书版权": "化妆电动清洁器说明书版权",
    "化妆镜": "JianYuanDa Mirror Technology",
    "化妆镜发光装置": "Roadway Retail",
    "匿名商标": "SK, LLC",
    "匿名案件": "SP, LLC",
    "匿名版权画": "匿名版权画",
    "匿名运动鞋外观专利及商标维权": "Anonymous Sneaker Patent",
    "发光二极管驱动系统": "Tianli New Tech",
    "可伸缩抽屉": "HK Sanli Trading",
    "可折叠宠物浴盆": "Foldable Pet Tub",
    "可调节抽屉隔板": "SpaceAid",
    "可调节自行车壁挂架": "可调节自行车壁挂架",
    "各类镜子专利": "Mirror Patent Collection",
    "吸尘器支架": "Jiashi Display Products",
    "哥斯拉大战金刚": "Godzilla vs. Kong (Legendary Pictures)",
    "商标匿名案件": "NVA",
    "园艺照明与通风装置及设备": "Kappa AgTech",
    "国人卖家枕头颈枕": "枕头/颈枕",
    "圣诞梯灯": "密封专利/版权",
    "塑料袋收纳盒": "塑料袋收纳盒",
    "墙壁赛车玩具车": "Wall Racer Toy Car",
    "壁挂式电暖器": "Liqi Electrical Appliances",
    "外星人充气服": "Alien Inflatable Costume",
    "多功能梳妆台": "Multi-function Vanity",
    "多国电源转换装置带过载保护": "Best Travel Electronics",
    "大运河肥皂商标": "Grand Canal Soap",
    "夹式风扇专利": "Aoyun Technology",
    "女士泳衣版权": "女士泳衣版权",
    "字母版权": "字母版权",
    "宠物攀爬帐篷": "宠物攀爬帐篷",
    "宠物汽车座椅设计专利": "Pet Car Seat Patent",
    "密封专利": "Sealed Patent",
    "密封版权": "Sealed Copyright",
    "小黄鸭针织玩偶": "小黄鸭针织玩偶",
    "尚官毛巾": "尚官毛巾",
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
    "折叠推车和植物展示架": "折叠推车和植物展示架",
    "折叠风扇专利": "Jisu Technology",
    "抽象的蓝色和米色的花版权": "抽象的蓝色和米色的花版权",
    "拉屎的狗": "拉屎的狗",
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
    "水杯包专利": "水杯包专利",
    "水龙头套装": "Faucet Kit",
    "汽车储物托盘整理系统": "Maodouya Automotive",
    "治愈花朵插画": "治愈花朵插画",
    "洗鞋袋": "Shoe Wash Bag",
    "洞洞鞋鞋灯": "Crocs Light Patent",
    "浆板饮料架": "Floatsup",
    "浴室和门版权": "浴室和门版权",
    "浴室收纳袋": "Bathroom Organizer",
    "清洁刷专利": "Jianjia Household Products",
    "火烈鸟套圈玩具": "Flamingo Ring Toss",
    "灰金绿色大理石图片": "抽象的蓝色和米色的花版权",
    "热转印打印机支架": "Langyan Agel E-Commerce",
    "照相亭": "Cometo Technology",
    "爱心烛台": "Heart Candle Holder",
    "版权": "版权",
    "狗狗磨牙棒": "Pawesome Pet Products",
    "独角兽瓶": "Chubby Gorilla",
    "电动汽车充电适配器": "Dropcases",
    "电磁屏蔽材料": "Switch Project",
    "电脑包专利": "Laptop Bag Patent",
    "电车配件小型充电适配器": "Dropcases",
    "益智玩具专利": "益智玩具专利",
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
    "舞蹈摄影作品": "舞蹈摄影作品",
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
    "金色花卉图案版权": "金色花卉图案版权",
    "锁匠服务": "Yellow Pages Photos",
    "门铰调节扳手专利": "门铰调节扳手专利",
    "防打结梳子专利": "Anti-Tangle Comb Patent",
    "防水防碎灯串": "Guanyi Light-Decoration",
    "陶瓷发光仙人掌": "Brush Strokes Pottery",
    "零食收纳盒": "零食收纳盒",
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


# ── Court code mapping (PACER-style 4-letter abbrev) ──────────────────────
# Used as part of the composite key (case_number, court_code) to distinguish
# cases that share the same case_number across different federal districts.
#
# Patterns are matched case-insensitively as substrings against the court
# string. Order matters for longer patterns to match first.
_COURT_CODE_PATTERNS = [
    # Illinois
    ("ILND", ("illinois northern", "northern district of illinois",
              "n.d. ill", "nd ill", "伊利诺伊州北区", "伊利诺伊北区")),
    ("ILSD", ("illinois southern", "southern district of illinois",
              "s.d. ill", "伊利诺伊州南区")),
    ("ILCD", ("illinois central", "central district of illinois",
              "c.d. ill", "伊利诺伊州中区")),
    # Florida
    ("FLSD", ("florida southern", "southern district of florida",
              "s.d. fla", "佛罗里达州南区", "佛州南区")),
    ("FLMD", ("florida middle", "middle district of florida",
              "佛罗里达州中区")),
    ("FLND", ("florida northern", "northern district of florida",
              "佛罗里达州北区")),
    # New York
    ("NYSD", ("new york southern", "southern district of new york",
              "s.d.n.y", "纽约州南区", "纽约南区")),
    ("NYED", ("new york eastern", "eastern district of new york",
              "e.d.n.y", "纽约州东区")),
    ("NYND", ("new york northern", "northern district of new york",
              "纽约州北区")),
    ("NYWD", ("new york western", "western district of new york",
              "纽约州西区")),
    # California
    ("CACD", ("california central", "central district of california",
              "c.d. cal", "加州中区", "加利福尼亚州中区")),
    ("CAED", ("california eastern", "eastern district of california",
              "加州东区", "加利福尼亚州东区")),
    ("CAND", ("california northern", "northern district of california",
              "加州北区", "加利福尼亚州北区")),
    ("CASD", ("california southern", "southern district of california",
              "加州南区", "加利福尼亚州南区")),
    # Texas
    ("TXND", ("texas northern", "northern district of texas",
              "德州北区", "得克萨斯州北区", "北德州")),
    ("TXSD", ("texas southern", "southern district of texas",
              "德州南区", "得克萨斯州南区", "南德州")),
    ("TXED", ("texas eastern", "eastern district of texas",
              "德州东区", "得克萨斯州东区", "东德州")),
    ("TXWD", ("texas western", "western district of texas",
              "德州西区", "得克萨斯州西区", "西德州")),
    # Pennsylvania
    ("PAED", ("pennsylvania eastern", "eastern district of pennsylvania",
              "宾夕法尼亚州东区")),
    ("PAWD", ("pennsylvania western", "western district of pennsylvania",
              "宾夕法尼亚州西区")),
    ("PAMD", ("pennsylvania middle", "middle district of pennsylvania",
              "宾夕法尼亚州中区")),
    # Ohio
    ("OHND", ("ohio northern", "northern district of ohio",
              "俄亥俄州北区")),
    ("OHSD", ("ohio southern", "southern district of ohio",
              "俄亥俄州南区")),
    # Georgia
    ("GAND", ("georgia northern", "northern district of georgia",
              "佐治亚州北区")),
    ("GASD", ("georgia southern", "southern district of georgia",
              "佐治亚州南区")),
    ("GAMD", ("georgia middle", "middle district of georgia",
              "佐治亚州中区")),
    # Washington
    ("WAWD", ("washington western", "western district of washington",
              "华盛顿州西区")),
    ("WAED", ("washington eastern", "eastern district of washington",
              "华盛顿州东区")),
    # New Jersey (single district)
    ("NJD",  ("new jersey", "district of new jersey", "新泽西州", ", new jersey")),
    # Maryland (single district)
    ("MDD",  ("district of maryland", "马里兰州", ", maryland")),
    # Virginia
    ("VAED", ("virginia eastern", "eastern district of virginia",
              "弗吉尼亚州东区")),
    ("VAWD", ("virginia western", "western district of virginia",
              "弗吉尼亚州西区")),
    # North Carolina
    ("NCWD", ("north carolina western", "western district of north carolina",
              "北卡罗来纳州西区")),
    ("NCMD", ("north carolina middle", "middle district of north carolina",
              "北卡罗来纳州中区")),
    ("NCED", ("north carolina eastern", "eastern district of north carolina",
              "北卡罗来纳州东区")),
    # Michigan
    ("MIED", ("michigan eastern", "eastern district of michigan",
              "密歇根州东区")),
    ("MIWD", ("michigan western", "western district of michigan",
              "密歇根州西区")),
    # Massachusetts (single district)
    ("MAD",  ("district of massachusetts", "马萨诸塞州", ", massachusetts")),
    # Nevada (single district)
    ("NVD",  ("district of nevada", "内华达州", ", nevada")),
    # Arizona (single district)
    ("AZD",  ("district of arizona", "亚利桑那州", ", arizona")),
    # Colorado (single district)
    ("COD",  ("district of colorado", "科罗拉多州", ", colorado")),
    # Delaware (single district)
    ("DED",  ("district of delaware", "特拉华州", ", delaware")),
    # Minnesota (single district)
    ("MND",  ("district of minnesota", "明尼苏达州", ", minnesota")),
    # Oregon (single district)
    ("ORD",  ("district of oregon", "俄勒冈州", ", oregon")),
    # Utah (single district)
    ("UTD",  ("district of utah", "犹他州", ", utah")),
    # Connecticut (single district)
    ("CTD",  ("district of connecticut", "康涅狄格州", ", connecticut")),
    # DC
    ("DCD",  ("district of columbia", "哥伦比亚特区", "华盛顿特区")),
    # Puerto Rico
    ("PRD",  ("district of puerto rico", "波多黎各")),
    # Indiana
    ("INND", ("indiana northern", "northern district of indiana",
              "印第安纳州北区")),
    ("INSD", ("indiana southern", "southern district of indiana",
              "印第安纳州南区")),
    # Missouri
    ("MOED", ("missouri eastern", "eastern district of missouri",
              "密苏里州东区")),
    ("MOWD", ("missouri western", "western district of missouri",
              "密苏里州西区")),
    # Tennessee
    ("TNED", ("tennessee eastern", "eastern district of tennessee",
              "田纳西州东区")),
    ("TNMD", ("tennessee middle", "middle district of tennessee",
              "田纳西州中区")),
    ("TNWD", ("tennessee western", "western district of tennessee",
              "田纳西州西区")),
    # Wisconsin
    ("WIED", ("wisconsin eastern", "eastern district of wisconsin",
              "威斯康星州东区")),
    ("WIWD", ("wisconsin western", "western district of wisconsin",
              "威斯康星州西区")),
    # Kentucky
    ("KYED", ("kentucky eastern", "eastern district of kentucky",
              "肯塔基州东区")),
    ("KYWD", ("kentucky western", "western district of kentucky",
              "肯塔基州西区")),
    # Oklahoma
    ("OKND", ("oklahoma northern", "northern district of oklahoma",
              "俄克拉何马州北区", "俄克拉荷马州北区")),
    ("OKED", ("oklahoma eastern", "eastern district of oklahoma",
              "俄克拉何马州东区", "俄克拉荷马州东区")),
    ("OKWD", ("oklahoma western", "western district of oklahoma",
              "俄克拉何马州西区", "俄克拉荷马州西区")),
    # Arkansas
    ("ARED", ("arkansas eastern", "eastern district of arkansas",
              "阿肯色州东区")),
    ("ARWD", ("arkansas western", "western district of arkansas",
              "阿肯色州西区")),
    # Alabama
    ("ALND", ("alabama northern", "northern district of alabama",
              "阿拉巴马州北区", "亚拉巴马州北区")),
    ("ALMD", ("alabama middle", "middle district of alabama",
              "阿拉巴马州中区", "亚拉巴马州中区")),
    ("ALSD", ("alabama southern", "southern district of alabama",
              "阿拉巴马州南区", "亚拉巴马州南区")),
    # Mississippi
    ("MSND", ("mississippi northern", "northern district of mississippi",
              "密西西比州北区")),
    ("MSSD", ("mississippi southern", "southern district of mississippi",
              "密西西比州南区")),
    # Louisiana
    ("LAED", ("louisiana eastern", "eastern district of louisiana",
              "路易斯安那州东区")),
    ("LAMD", ("louisiana middle", "middle district of louisiana",
              "路易斯安那州中区")),
    ("LAWD", ("louisiana western", "western district of louisiana",
              "路易斯安那州西区")),
    # West Virginia
    ("WVND", ("west virginia northern", "northern district of west virginia",
              "西弗吉尼亚州北区")),
    ("WVSD", ("west virginia southern", "southern district of west virginia",
              "西弗吉尼亚州南区")),
    # Iowa
    ("IAND", ("iowa northern", "northern district of iowa",
              "爱荷华州北区")),
    ("IASD", ("iowa southern", "southern district of iowa",
              "爱荷华州南区")),
    # Kansas (single)
    ("KSD",  ("district of kansas", "堪萨斯州", ", kansas", "kansas")),
    # Nebraska (single)
    ("NED",  ("district of nebraska", "内布拉斯加州", ", nebraska")),
    # New Mexico (single)
    ("NMD",  ("district of new mexico", "新墨西哥州", ", new mexico")),
    # South Carolina (single)
    ("SCD",  ("district of south carolina", "南卡罗来纳州", ", south carolina")),
    # Idaho (single)
    ("IDD",  ("district of idaho", "爱达荷州", ", idaho")),
    # Hawaii (single)
    ("HID",  ("district of hawaii", "夏威夷州", ", hawaii")),
    # Alaska (single)
    ("AKD",  ("district of alaska", "阿拉斯加州", ", alaska")),
    # Montana (single)
    ("MTD",  ("district of montana", "蒙大拿州", ", montana")),
    # Wyoming (single)
    ("WYD",  ("district of wyoming", "怀俄明州", ", wyoming")),
    # New Hampshire (single)
    ("NHD",  ("district of new hampshire", "新罕布什尔州", ", new hampshire")),
    # Maine (single)
    ("MED",  ("district of maine", "缅因州", ", maine")),
    # Vermont (single)
    ("VTD",  ("district of vermont", "佛蒙特州", ", vermont")),
    # Rhode Island (single)
    ("RID",  ("district of rhode island", "罗得岛州", ", rhode island")),
    # North Dakota (single)
    ("NDD",  ("district of north dakota", "北达科他州", ", north dakota")),
    # South Dakota (single)
    ("SDD",  ("district of south dakota", "南达科他州", ", south dakota")),
    # Also handle the Chinese variant "南部" ↔ "南区" mismatch:
    ("FLSD_alt", ("佛罗里达州南部",)),  # will be collapsed below
]

# Collapse *_alt aliases to the real code
_COURT_CODE_PATTERNS = [
    (code.replace("_alt", "") if code.endswith("_alt") else code, patterns)
    for code, patterns in _COURT_CODE_PATTERNS
]


# Set of all valid court codes (for direct-match short-circuit)
_VALID_COURT_CODES = {code for code, _ in _COURT_CODE_PATTERNS}


def _normalize_court_text(s: str) -> str:
    """Normalize a court string for fuzzy matching (Chinese + English)."""
    t = s.casefold().strip()
    # Chinese variants → canonical form
    t = (t
        .replace("地方法院", "法院")
        .replace("地区法院", "法院")
        .replace("联邦地方", "")
        .replace("联邦", "")
        .replace("南部", "南区")
        .replace("北部", "北区")
        .replace("东部", "东区")
        .replace("西部", "西区")
        .replace("中部", "中区")
        .replace("中央", "中区")
        .replace("德克萨斯", "德州")
        .replace("得克萨斯", "德州")
        .replace("乔治亚", "佐治亚")
        .replace("罗莱纳", "罗来纳")
        .replace("罗德岛", "罗得岛")
        # Drop state suffix "州" so "佛罗里达南区" matches "佛罗里达州南区"
        .replace("州", "")
    )
    return t


def court_to_code(value: Optional[str]) -> str:
    """Map a court name (any language/format) to a short PACER-style code.

    Returns "" if the court is unknown/empty. The empty string is still a
    valid key in the (case_number, court_code) composite — it just means
    "we don't know which court this came from", which is a meaningful
    partition for cases that literally lack court info.
    """
    text = normalize_text(value)
    if not text:
        return ""
    haystack = text.casefold().strip()

    # Direct-match short-circuit: input is already a valid code (e.g. "flsd")
    if haystack.upper() in _VALID_COURT_CODES:
        return haystack.upper()

    # Normalize haystack and try to match against normalized patterns
    norm_haystack = _normalize_court_text(text)
    for code, patterns in _COURT_CODE_PATTERNS:
        for pat in patterns:
            norm_pat = _normalize_court_text(pat)
            if norm_pat and norm_pat in norm_haystack:
                return code

    return ""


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
