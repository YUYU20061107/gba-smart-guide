"""美食层：广州老字号与品类数据集，排程时按地理位置就近插入。"""
from __future__ import annotations

from .models import Restaurant
from .planner import haversine_km

# id, 名称, 英文, lat, lng, 区, 品类, 人均, 招牌, 评分
_RAW = [
    ("taotaoju", "陶陶居（上下九总店）", "Tao Tao Ju", 23.1166, 113.2388, "荔湾区", "早茶", 90, "虾饺、烧鹅、冰镇咕噜肉", 4.6),
    ("diandude", "点都德（聚福楼）", "Dian Dou De", 23.1280, 113.2590, "越秀区", "早茶", 75, "金莎海虾红米肠、虾饺皇", 4.6),
    ("guangzhou-restaurant", "广州酒家（文昌店）", "Guangzhou Restaurant", 23.1195, 113.2420, "荔湾区", "粤菜/早茶", 110, "文昌鸡、老火靓汤", 4.6),
    ("bingsheng", "炳胜品味（天河店）", "Bing Sheng", 23.1310, 113.3300, "天河区", "粤菜", 150, "脆皮叉烧、菠萝包", 4.7),
    ("huishijia", "惠食佳（滨江店）", "Hui Shi Jia", 23.1035, 113.2850, "海珠区", "啫啫煲", 120, "啫啫黄鳝煲、蚝仔烙", 4.6),
    ("yinji", "银记肠粉（上九路店）", "Yin Ji Rice Rolls", 23.1160, 113.2400, "荔湾区", "肠粉", 25, "鲜虾牛肉肠、艇仔粥", 4.5),
    ("chentianji", "陈添记（十五甫）", "Chen Tian Ji", 23.1170, 113.2370, "荔湾区", "小吃", 30, "爽鱼皮、艇仔粥", 4.4),
    ("aponiuzha", "阿婆牛杂（北京路店）", "Apo Beef Offal", 23.1245, 113.2640, "越秀区", "牛杂", 35, "萝卜牛杂、面筋", 4.4),
    ("panxi", "泮溪酒家", "Panxi Restaurant", 23.1258, 113.2368, "荔湾区", "早茶", 100, "泮塘五秀、马蹄糕", 4.5),
    ("lianhuashan-food", "莲香楼（上下九）", "Lian Xiang Lou", 23.1158, 113.2385, "荔湾区", "早茶/手信", 70, "莲蓉月饼、鸡仔饼", 4.4),
    ("nanxin", "南信牛奶甜品专家", "Nan Xin Desserts", 23.1162, 113.2398, "荔湾区", "糖水", 30, "双皮奶、姜撞奶", 4.6),
    ("wuzhanji", "吴财记面家", "Wu Cai Ji Noodles", 23.1185, 113.2445, "荔湾区", "云吞面", 35, "牛腩捞面、炸云吞", 4.5),
    ("zhenzhen", "珍珍小食店（西华路）", "Zhen Zhen Snacks", 23.1305, 113.2505, "荔湾区", "小吃", 30, "牛三星、啫啫珍珠粉", 4.6),
    ("shifu", "食盈碗仔翅（西华路）", "Shi Ying", 23.1298, 113.2495, "荔湾区", "小吃", 40, "人比花娇翅", 4.5),
    ("dagefan", "大鸽饭（体育西店）", "Da Ge Fan", 23.1300, 113.3210, "天河区", "粤菜", 95, "红烧乳鸽、鸽饭", 4.6),
    ("weizheng", "威邵鸡煲", "Wei Shao Chicken Pot", 23.1350, 113.2900, "越秀区", "鸡煲", 85, "炭炉鸡煲", 4.5),
    ("rongji", "容记猪脚姜", "Rong Ji", 23.1210, 113.2550, "越秀区", "小吃", 25, "猪脚姜醋蛋", 4.4),
    ("baohua", "宝华面店", "Bao Hua Noodles", 23.1168, 113.2382, "荔湾区", "云吞面", 30, "鲜虾云吞面、猪手面", 4.5),
    ("shawan-jiang", "沙湾奶牛皇后", "Shawan Milk Queen", 22.9005, 113.3292, "番禺区", "糖水", 25, "姜埋奶、双皮奶", 4.6),
    ("shunde-food", "顺德公·水乡私房菜", "Shunde Private Kitchen", 22.9500, 113.3400, "番禺区", "顺德菜", 110, "桑拿鸡、鱼生", 4.5),
    ("taikoo-food", "太古仓江边餐吧", "Taikoo Riverside Dining", 23.0858, 113.2458, "海珠区", "西餐/酒吧", 130, "江景位、精酿", 4.4),
    ("party-pier-food", "琶醍江景餐厅", "Party Pier Dining", 23.1020, 113.3242, "海珠区", "西餐/酒吧", 140, "珠江夜景位", 4.4),
    ("dongshan-cafe", "东山口咖啡馆群", "Dongshankou Cafes", 23.1240, 113.2938, "越秀区", "咖啡", 45, "特调咖啡、洋楼景观", 4.5),
    ("beijinglu-food", "北京路老字号食街", "Beijing Road Food Street", 23.1248, 113.2644, "越秀区", "综合", 60, "太平馆、皇上皇", 4.4),
]

RESTAURANTS: list[Restaurant] = [
    Restaurant(id=r[0], name=r[1], name_en=r[2], lat=r[3], lng=r[4], district=r[5],
               cuisine=r[6], avg_price=r[7], signature=r[8], rating=r[9])
    for r in _RAW
]


def nearest_restaurant(lat: float, lng: float,
                       max_price: float | None = None) -> Restaurant:
    pool = [r for r in RESTAURANTS if max_price is None or r.avg_price <= max_price] or RESTAURANTS
    return min(pool, key=lambda r: haversine_km((lat, lng), (r.lat, r.lng)))
