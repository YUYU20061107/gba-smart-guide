"""广州年度活动日历（月份级，演示数据，实际日期以官方公布为准）。"""
EVENTS = [
    (1, "迎春花市（除夕前）", "Spring Flower Fair"),
    (2, "广州乞巧/元宵灯会", "Lantern Festival"),
    (3, "广州国际龙舟邀请赛备赛季·赏花季", "Flower Season"),
    (4, "春季广交会（4月15日-5月5日）", "Canton Fair (Spring)"),
    (5, "端午龙舟赛（珠江/车陂）", "Dragon Boat Races"),
    (6, "广州国际美食节预热·荔枝季", "Lychee Season"),
    (7, "暑期长隆/水上乐园旺季", "Summer Peak"),
    (8, "七夕乞巧文化节（天河珠村）", "Qixi Festival"),
    (9, "中秋灯会（文化公园/云台花园）", "Mid-Autumn Lanterns"),
    (10, "秋季广交会（10月15日-11月4日）", "Canton Fair (Autumn)"),
    (11, "广州国际灯光节·广州马拉松", "Light Festival & Marathon"),
    (12, "广州国际美食节·跨年倒数（广州塔）", "Food Festival & New Year"),
]

def events_for_month(month: int) -> list[str]:
    return [f"{name}（{en}）" for m, name, en in EVENTS if m == month]
