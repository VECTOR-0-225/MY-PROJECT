import json
import random
from datetime import datetime, timedelta

# ==========================================
# 浙工大图书系统 v8.0 数据生成器 (通用学科版)
# ==========================================

CATEGORIES = ["计算机", "文学", "历史", "数学", "艺术"]

# 素材库：用于拼接书名
TITLES = {
    "计算机": ["Python编程", "Java核心技术", "深度学习导论", "算法之美", "黑客攻防", "区块链原理", "数据库系统", "云原生架构", "Linux私房菜"],
    "文学": ["百年孤独", "活着", "围城", "三体", "解忧杂货店", "追风筝的人", "白鹿原", "红楼梦", "人间失格"],
    "历史": ["明朝那些事儿", "全球通史", "万历十五年", "中国历代政治得失", "人类简史", "大秦帝国", "枪炮、病菌与钢铁"],
    "数学": ["微积分之屠龙宝刀", "线性代数应该这样学", "概率论沉思录", "数学之美", "费马大定理", "统计学原理", "具体数学"],
    "艺术": ["艺术的故事", "配色设计原理", "电影镜头设计", "设计心理学", "西方美术史", "写给大家的设计书", "光影之美"]
}

SUFFIXES = ["精讲", "实战", "指南", "全集", "鉴赏", "通识", "原理", "演义", "手记"]
PUBLISHERS = ["清华大学出版社", "人民文学出版社", "机械工业出版社", "商务印书馆", "浙江大学出版社", "中信出版社", "中华书局"]

# 简介模板
DESCRIPTIONS = [
    "本书由{author}倾力打造，详细阐述了{category}领域的核心概念。出版于{year}年，是{publisher}的年度畅销书。",
    "这是一本关于{title}的经典之作。作者通过丰富的案例，深入浅出地讲解了相关知识，适合所有对{category}感兴趣的读者。",
    "豆瓣高分神作！本书以独特的视角剖析了{category}的发展历程，{publisher}重磅推荐。",
    "无论是初学者还是专业人士，都能从这本书中获益匪浅。库存仅剩{stock}本，欲借从速！"
]

def get_random_date():
    """生成 2000-2024 之间的随机日期"""
    start_date = datetime(2000, 1, 1)
    end_date = datetime(2024, 12, 31)
    days_between = (end_date - start_date).days
    random_days = random.randrange(days_between)
    return (start_date + timedelta(days=random_days)).strftime("%Y-%m-%d")

def generate_data():
    books = []
    
    # 生成 100 本书
    for i in range(100):
        category = random.choice(CATEGORIES)
        base_title = random.choice(TITLES[category])
        # 30% 概率加后缀，让书名更丰富
        if random.random() > 0.7:
            title = f"{base_title}{random.choice(SUFFIXES)}"
        else:
            title = base_title
            
        author = f"专家作者{random.randint(1, 50)}"
        publisher = random.choice(PUBLISHERS)
        pub_date = get_random_date()
        year = pub_date.split("-")[0]
        
        # 库存 1-5 本
        total_stock = random.randint(1, 5)
        
        # 生成简介
        desc = random.choice(DESCRIPTIONS).format(
            author=author, category=category, year=year, 
            publisher=publisher, title=title, stock=total_stock
        )
        
        books.append({
            "title": f"{title} (第{random.randint(1,9)}版)" if random.random()>0.8 else title,
            "author": author,
            # 生成 9787 开头的 13 位 ISBN
            "isbn": f"9787{str(i + 10000).zfill(8)}",
            "category": category,
            "description": desc,
            "publisher": publisher,
            "pub_date": pub_date,
            "total_stock": total_stock,
            "current_stock": total_stock, # 初始状态全部在馆
            "borrow_records": [],
            "reservations": []
        })

    # 写入文件
    with open("library_data.json", "w", encoding="utf-8") as f:
        json.dump(books, f, ensure_ascii=False, indent=4)
    
    print(f"🎉 成功生成 100 本{CATEGORIES}领域的书籍数据！")
    print("📚 每本书都包含库存、出版社、出版时间及简介信息。")

if __name__ == "__main__":
    generate_data()