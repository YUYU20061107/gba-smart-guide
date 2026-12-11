"""主题路线库：一键套用生成。"""
from .models import Rhythm, Theme

THEMES = [
    Theme(id="morning-tea", name="老广早茶线", name_en="Cantonese Morning Tea", days=1,
          description="一盅两件叹世界：西关早茶+老城漫步", interests=["美食", "文化"],
          rhythm=Rhythm.relaxed, poi_ids=["lizhiwan", "yongqingfang", "shangxiajiu", "chen-clan"]),
    Theme(id="pearl-night", name="珠江夜游线", name_en="Pearl River by Night", days=1,
          description="花城广场日落→海心沙→珠江夜游→广州塔", interests=["夜景", "地标"],
          rhythm=Rhythm.relaxed, poi_ids=["huacheng-square", "haixinsha", "pearl-river-cruise", "canton-tower"]),
    Theme(id="family", name="亲子遛娃线", name_en="Family & Kids", days=2,
          description="动物园、博物馆、科学中心，推车友好优先", interests=["亲子"],
          rhythm=Rhythm.relaxed, poi_ids=["guangzhou-zoo", "guangdong-museum", "science-center", "haizhu-wetland", "chimelong"]),
    Theme(id="couple", name="情侣约会线", name_en="Couples Date", days=1,
          description="东山口咖啡→二沙岛草坪→太古仓日落晚餐", interests=["拍照", "休闲", "夜景"],
          rhythm=Rhythm.relaxed, poi_ids=["dongshankou", "er-sha-island", "taikoo-warehouse", "party-pier"]),
    Theme(id="photo", name="摄影出片线", name_en="Photography Spots", days=1,
          description="沙面洋楼、圣心大教堂、大佛寺夜景、东山口", interests=["拍照", "建筑"],
          rhythm=Rhythm.normal, poi_ids=["shamian", "sacred-heart", "dongshankou", "dapanying", "canton-tower"]),
    Theme(id="history", name="历史人文线", name_en="History & Culture", days=2,
          description="南越王墓、陈家祠、黄埔军校、农讲所", interests=["历史", "文化", "博物馆"],
          rhythm=Rhythm.normal, poi_ids=["nanyue-museum", "chen-clan", "whampoa-academy", "peasant-movement-institute", "sun-yat-sen-hall", "yuexiu-park"]),
    Theme(id="rainy", name="雨天室内线", name_en="Rainy Day Indoors", days=1,
          description="博物馆+图书馆+K11，全程室内不湿鞋", interests=["博物馆", "文化", "购物"],
          rhythm=Rhythm.relaxed, poi_ids=["guangdong-museum", "guangzhou-library", "k11", "science-center"]),
    Theme(id="blitz", name="特种兵一日线", name_en="One-Day Blitz", days=1,
          description="一天打卡五大经典，步数两万起", interests=["地标", "历史", "美食"],
          rhythm=Rhythm.intense, poi_ids=["chen-clan", "shamian", "beijing-road", "huacheng-square", "canton-tower"]),
]
THEME_MAP = {t.id: t for t in THEMES}
