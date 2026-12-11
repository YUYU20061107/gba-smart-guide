"""演示模式内置数据集：广州真实景点（坐标为近似 WGS-84，门票为参考价）。

无高德 Key 时系统以此数据集全功能运行；有 Key 时景点可由高德 POI 搜索补充。
"""
from __future__ import annotations

from .models import POI

# id, 名称, lat, lng, 区, 类别, 评分, 时长min, 门票, 简介, 开放时间
_RAW = [
    ("canton-tower", "广州塔", 23.1065, 113.3245, "海珠区", ["地标", "夜景", "亲子"], 4.8, 120, 150, "小蛮腰，登塔俯瞰珠江新城与珠江两岸，夜景尤佳。", "09:30-22:30"),
    ("chen-clan", "陈家祠", 23.1286, 113.2419, "荔湾区", ["历史", "建筑", "文化"], 4.8, 90, 10, "岭南建筑艺术明珠，砖雕、木雕、石雕集大成。", "09:00-17:30"),
    ("shamian", "沙面岛", 23.1095, 113.2395, "荔湾区", ["建筑", "拍照", "休闲"], 4.7, 90, 0, "欧陆风情建筑群，榕树浓荫，适合散步拍照。", "全天开放"),
    ("yongqingfang", "永庆坊", 23.1188, 113.2406, "荔湾区", ["文化", "美食", "拍照"], 4.6, 90, 0, "西关老城活化街区，粤剧艺术博物馆与骑楼街巷。", "全天开放"),
    ("beijing-road", "北京路步行街", 23.1248, 113.2644, "越秀区", ["美食", "购物", "历史"], 4.6, 120, 0, "千年古道遗址与商业街叠合，老字号食肆云集。", "全天开放"),
    ("baiyun-mountain", "白云山", 23.1833, 113.2983, "白云区", ["自然", "登山", "休闲"], 4.7, 240, 5, "羊城第一秀，摩星岭可俯瞰全城，索道上下省力。", "06:00-21:00"),
    ("chimelong", "长隆旅游度假区", 22.9986, 113.3276, "番禺区", ["亲子", "乐园", "动物"], 4.8, 480, 250, "野生动物世界与欢乐世界，亲子游整天项目。", "09:30-18:00"),
    ("pearl-river-cruise", "珠江夜游", 23.1122, 113.2719, "越秀区", ["夜景", "休闲", "地标"], 4.6, 70, 98, "天字码头登船，两岸灯光与广州塔同框。", "18:30-22:30"),
    ("sacred-heart", "圣心大教堂", 23.1167, 113.2592, "越秀区", ["建筑", "历史", "拍照"], 4.7, 60, 0, "全石结构哥特式教堂，彩色玻璃窗极美。", "09:00-17:00"),
    ("yuexiu-park", "越秀公园", 23.1406, 113.2649, "越秀区", ["自然", "历史", "休闲"], 4.6, 120, 0, "五羊石像与镇海楼，广州城市原点。", "06:00-22:00"),
    ("guangdong-museum", "广东省博物馆", 23.1178, 113.3204, "天河区", ["文化", "博物馆", "亲子"], 4.7, 150, 0, "潮州木雕、端砚与海洋馆，免费需预约。", "09:00-17:00"),
    ("huacheng-square", "花城广场", 23.1187, 113.3216, "天河区", ["地标", "夜景", "休闲"], 4.6, 60, 0, "城市客厅，广州塔最佳观景位之一。", "全天开放"),
    ("haixinsha", "海心沙", 23.1128, 113.3186, "天河区", ["地标", "夜景", "休闲"], 4.5, 60, 0, "亚运开幕式场地，江心小岛看塔角度独特。", "全天开放"),
    ("shangxiajiu", "上下九步行街", 23.1164, 113.2390, "荔湾区", ["美食", "购物", "历史"], 4.4, 90, 0, "骑楼老街，陶陶居、莲香楼等老字号。", "全天开放"),
    ("lizhiwan", "荔枝湾涌", 23.1227, 113.2353, "荔湾区", ["文化", "休闲", "美食"], 4.5, 90, 0, "一湾溪水绿，两岸荔枝红，西关水乡风情。", "全天开放"),
    ("yuyin-garden", "余荫山房", 22.9969, 113.3880, "番禺区", ["园林", "建筑", "文化"], 4.6, 90, 18, "岭南四大名园之一，小巧精致的私家园林。", "08:00-18:00"),
    ("baomo-garden", "宝墨园", 22.9036, 113.3078, "番禺区", ["园林", "文化", "亲子"], 4.6, 150, 54, "岭南园林与包公文化，锦鲤成群。", "08:30-17:30"),
    ("whampoa-academy", "黄埔军校旧址", 23.0863, 113.4205, "黄埔区", ["历史", "文化"], 4.6, 90, 0, "长洲岛上，近代军事教育摇篮，免费预约。", "09:00-17:00"),
    ("nanyue-museum", "南越王博物院", 23.1385, 113.2625, "越秀区", ["博物馆", "历史", "文化"], 4.7, 120, 10, "西汉南越王墓原址，丝缕玉衣镇馆之宝。", "09:00-17:30"),
    ("guangzhou-zoo", "广州动物园", 23.1403, 113.3006, "越秀区", ["亲子", "动物", "休闲"], 4.5, 180, 20, "市中心动物园，熊猫馆人气高，票价亲民。", "08:00-18:00"),
    ("botanical-garden", "华南国家植物园", 23.1847, 113.3654, "天河区", ["自然", "亲子", "拍照"], 4.7, 180, 20, "温室群与龙洞琪林，城市绿肺。", "07:30-17:30"),
    ("lingnan-impression", "岭南印象园", 23.0362, 113.4033, "番禺区", ["文化", "亲子", "建筑"], 4.4, 150, 60, "大学城旁的岭南民俗村落，练溪村原貌。", "09:00-17:00"),
    ("shawan-ancient-town", "沙湾古镇", 22.9003, 113.3289, "番禺区", ["古镇", "美食", "文化"], 4.5, 150, 0, "800 年历史古镇，沙湾姜埋奶发源地。", "全天开放"),
    ("lotus-mountain", "莲花山", 22.9906, 113.5078, "番禺区", ["自然", "历史", "登山"], 4.5, 180, 54, "古采石场遗迹与望海观音，狮子洋畔。", "07:00-19:00"),
    ("seagull-island", "海鸥岛", 22.8617, 113.5069, "番禺区", ["自然", "休闲", "拍照"], 4.3, 180, 0, "珠江口小岛，骑行、看海、吃河鲜。", "全天开放"),
    ("taikoo-warehouse", "太古仓码头", 23.0856, 113.2456, "海珠区", ["夜景", "美食", "休闲"], 4.5, 90, 0, "老仓库改的江边餐饮街区，日落时分最美。", "全天开放"),
    ("party-pier", "琶醍", 23.1019, 113.3241, "海珠区", ["夜景", "美食", "休闲"], 4.4, 90, 0, "珠江啤酒厂旧址，江边酒吧街与有轨电车。", "全天开放"),
    ("redtory", "红砖厂创意园", 23.1180, 113.3727, "天河区", ["拍照", "文化", "休闲"], 4.3, 90, 0, "罐头厂改造的艺术园区，红砖墙与涂鸦。", "全天开放"),
    ("dongshankou", "东山口", 23.1239, 113.2938, "越秀区", ["拍照", "建筑", "美食"], 4.6, 90, 0, "民国洋楼群与潮店咖啡，广州文艺地标。", "全天开放"),
    ("peasant-movement-institute", "农讲所旧址", 23.1259, 113.2754, "越秀区", ["历史", "建筑", "文化"], 4.6, 60, 0, "番禺学宫红墙黄瓦，被称广州小故宫。", "09:00-17:30"),
    ("sun-yat-sen-hall", "中山纪念堂", 23.1331, 113.2622, "越秀区", ["历史", "建筑", "地标"], 4.6, 60, 10, "吕彦直设计，八角攒尖顶与木棉王。", "09:00-17:30"),
    ("tianhe-city", "天河城·体育西商圈", 23.1322, 113.3223, "天河区", ["购物", "美食"], 4.5, 120, 0, "广州商业心脏，购物餐饮一站式。", "10:00-22:00"),
    ("xiguan-house", "西关大屋", 23.1199, 113.2368, "荔湾区", ["建筑", "历史", "文化"], 4.4, 60, 0, "趟栊门、满洲窗，看西关小姐的生活场景。", "09:00-17:00"),
    ("zhanxi-road-food", "西华路美食街", 23.1303, 113.2503, "荔湾区", ["美食"], 4.7, 90, 0, "本地人饭堂：肠粉、牛杂、糖水一条街。", "全天开放"),
    ("dapanying", "大佛寺", 23.1236, 113.2655, "越秀区", ["历史", "夜景", "建筑"], 4.6, 45, 0, "北京路旁千年古寺，夜晚亮灯如千与千寻。", "08:00-19:30"),
    ("er-sha-island", "二沙岛", 23.1089, 113.2976, "越秀区", ["休闲", "自然", "拍照"], 4.5, 90, 0, "珠江江心岛，草坪、美术馆与骑行道。", "全天开放"),
    ("guangzhou-library", "广州图书馆", 23.1170, 113.3188, "天河区", ["文化", "博物馆", "休闲"], 4.7, 90, 0, "花城广场旁的城市书房，南楼自习氛围好。", "09:00-21:00"),
    ("k11", "K11购物艺术中心", 23.1183, 113.3230, "天河区", ["购物", "拍照", "美食"], 4.5, 90, 0, "艺术商场，展览与餐饮兼具，雨天好去处。", "10:00-22:00"),
    ("guangdong-folk-museum", "广东民间工艺博物馆", 23.1286, 113.2419, "荔湾区", ["博物馆", "文化", "建筑"], 4.7, 90, 10, "即陈家祠内馆，岭南工艺精品。", "09:00-17:30"),
    ("liwan-lake", "荔湾湖公园", 23.1264, 113.2375, "荔湾区", ["自然", "休闲", "美食"], 4.5, 90, 0, "西关湖光，泮溪酒家在畔，晨练与早茶胜地。", "06:00-22:00"),
    ("haizhu-wetland", "海珠国家湿地公园", 23.0700, 113.3330, "海珠区", ["自然", "亲子", "拍照"], 4.6, 180, 20, "城央湿地，观鸟与花海，推车友好。", "09:00-17:00"),
    ("science-center", "广东科学中心", 23.0397, 113.3636, "番禺区", ["亲子", "博物馆", "文化"], 4.7, 240, 60, "大学城内大型科技馆，雨天亲子首选。", "09:30-16:30"),
    ("shangri-la-riverwalk", "阅江路滨水带", 23.1000, 113.3400, "海珠区", ["休闲", "夜景", "自然"], 4.4, 60, 0, "琶洲江边步道，宠物友好，看日落。", "全天开放"),
]

POIS: list[POI] = [
    POI(id=r[0], name=r[1], lat=r[2], lng=r[3], district=r[4], categories=r[5],
        rating=r[6], duration_min=r[7], ticket=r[8], description=r[9], open_hours=r[10])
    for r in _RAW
]


# 英文名 / 最近地铁 / 室内 / 友好标记（演示数据集补充字段）
_EN = {"canton-tower":"Canton Tower","chen-clan":"Chen Clan Ancestral Hall","shamian":"Shamian Island",
"yongqingfang":"Yongqing Fang","beijing-road":"Beijing Road","baiyun-mountain":"Baiyun Mountain",
"chimelong":"Chimelong Resort","pearl-river-cruise":"Pearl River Night Cruise","sacred-heart":"Sacred Heart Cathedral",
"yuexiu-park":"Yuexiu Park","guangdong-museum":"Guangdong Museum","huacheng-square":"Huacheng Square",
"haixinsha":"Haixinsha Island","shangxiajiu":"Shangxiajiu Pedestrian Street","lizhiwan":"Lizhiwan Creek",
"yuyin-garden":"Yuyin Garden","baomo-garden":"Baomo Garden","whampoa-academy":"Whampoa Military Academy",
"nanyue-museum":"Museum of the Nanyue King","guangzhou-zoo":"Guangzhou Zoo","botanical-garden":"South China Botanical Garden",
"lingnan-impression":"Lingnan Impression Park","shawan-ancient-town":"Shawan Ancient Town","lotus-mountain":"Lotus Mountain",
"seagull-island":"Seagull Island","taikoo-warehouse":"Taikoo Warehouse Wharf","party-pier":"Party Pier",
"redtory":"Redtory Art District","dongshankou":"Dongshankou","peasant-movement-institute":"Peasant Movement Institute",
"sun-yat-sen-hall":"Sun Yat-sen Memorial Hall","tianhe-city":"Tianhe City","xiguan-house":"Xiguan Grand House",
"zhanxi-road-food":"Xihua Road Food Street","dapanying":"Dafo Temple","er-sha-island":"Ersha Island",
"guangzhou-library":"Guangzhou Library","k11":"K11 Art Mall","guangdong-folk-museum":"Guangdong Folk Art Museum",
"liwan-lake":"Liwan Lake Park","haizhu-wetland":"Haizhu Wetland Park","science-center":"Guangdong Science Center",
"shangri-la-riverwalk":"Yuejiang Road Riverside"}
_METRO = {"canton-tower":"广州塔站 3号线/APM线","chen-clan":"陈家祠站 1/8号线","shamian":"黄沙站 1/6号线",
"yongqingfang":"黄沙站 1/6号线","beijing-road":"北京路站 6号线","baiyun-mountain":"白云公园站 2号线",
"chimelong":"汉溪长隆站 3/7号线","pearl-river-cruise":"海珠广场站 2/6号线","sacred-heart":"一德路站 6号线",
"yuexiu-park":"越秀公园站 2号线","guangdong-museum":"珠江新城站 3/5号线","huacheng-square":"珠江新城站 3/5号线",
"haixinsha":"海心沙站 APM线","shangxiajiu":"长寿路站 1号线","lizhiwan":"长寿路站 1号线",
"yuyin-garden":"南村万博站 7号线转公交","baomo-garden":"市桥站 3号线转公交","whampoa-academy":"鱼珠站 5号线转轮渡",
"nanyue-museum":"越秀公园站 2号线","guangzhou-zoo":"动物园站 5号线","botanical-garden":"植物园站 6号线",
"lingnan-impression":"大学城南站 4/7号线","shawan-ancient-town":"市桥站 3号线转公交","lotus-mountain":"石碁站 4号线转公交",
"seagull-island":"石碁站 4号线转公交","taikoo-warehouse":"沙园站 8号线","party-pier":"广州塔站 3号线",
"redtory":"员村站 5号线","dongshankou":"东山口站 1/6号线","peasant-movement-institute":"农讲所站 1号线",
"sun-yat-sen-hall":"纪念堂站 2号线","tianhe-city":"体育西路站 1/3号线","xiguan-house":"长寿路站 1号线",
"zhanxi-road-food":"西门口站 1号线","dapanying":"北京路站 6号线","er-sha-island":"五羊邨站 5号线",
"guangzhou-library":"珠江新城站 3/5号线","k11":"珠江新城站 3/5号线","guangdong-folk-museum":"陈家祠站 1/8号线",
"liwan-lake":"中山八站 5号线","haizhu-wetland":"大塘站 3号线","science-center":"大学城南站 4/7号线",
"shangri-la-riverwalk":"琶洲站 8号线"}
_INDOOR = {"guangdong-museum","nanyue-museum","guangzhou-library","k11","science-center","tianhe-city",
"chen-clan","guangdong-folk-museum","xiguan-house","sun-yat-sen-hall","peasant-movement-institute","sacred-heart"}
_PET = {"er-sha-island","shangri-la-riverwalk","seagull-island","haixinsha"}
_NO_STROLLER = {"baiyun-mountain","lotus-mountain","whampoa-academy"}
for _p in POIS:
    _p.name_en = _EN.get(_p.id, _p.name)
    _p.metro = _METRO.get(_p.id, "")
    _p.indoor = _p.id in _INDOOR
    _p.pet_friendly = _p.id in _PET
    _p.stroller_friendly = _p.id not in _NO_STROLLER
    _p.accessible = _p.id not in {"baiyun-mountain", "lotus-mountain"}

# 常用出发点（酒店/枢纽近似坐标）
START_POINTS: dict[str, tuple[float, float]] = {
    "花城广场": (23.1187, 113.3216),
    "广州南站": (22.9886, 113.2693),
    "广州站": (23.1507, 113.2559),
    "广州东站": (23.1524, 113.3243),
    "北京路": (23.1248, 113.2644),
    "白云机场": (23.3924, 113.2988),
}

ALL_INTERESTS = sorted({c for p in POIS for c in p.categories})
