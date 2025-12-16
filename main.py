import streamlit as st
import pandas as pd
import json
import os
import time
import hashlib
import re
import uuid
import altair as alt
from datetime import datetime, timedelta

# ==========================================
# 0. 全局配置 & 工具函数
# ==========================================
SYSTEM_NAME = "浙江工业大学图书管理系统 v8.5"
DATA_FILE = "library_data.json"
USER_FILE = "users_data.json"
COMMENT_FILE = "comments_data.json"

# 业务规则
MAX_BORROW_LIMIT = 3
BORROW_DAYS_LIMIT = 14
RENEW_DAYS = 7
MAX_RENEW_COUNT = 1

def get_current_time():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def validate_password(password):
    if not (8 <= len(password) <= 16):
        return False, "⚠️ 密码长度必须在 8-16 位之间"
    if not re.search(r'[A-Za-z]', password):
        return False, "⚠️ 密码必须包含英文字母"
    if not re.search(r'[0-9]', password):
        return False, "⚠️ 密码必须包含数字"
    return True, "✅ 密码格式正确"

# ==========================================
# 1. 核心数据类 (Model)
# ==========================================

class Book:
    def __init__(self, title, author, isbn, category, description, 
                 publisher, pub_date, total_stock, current_stock,
                 borrow_records=None, reservations=None):
        self.title = title
        self.author = author
        self.isbn = str(isbn)
        self.category = category
        self.description = description
        self.publisher = publisher
        self.pub_date = pub_date
        self.total_stock = int(total_stock)
        self.current_stock = int(current_stock)
        self.borrow_records = borrow_records if borrow_records else []
        self.reservations = reservations if reservations else [] # 存储预约的用户名列表

class Comment:
    def __init__(self, isbn, username, content, reply_to=None, reply_to_user=None, likes=0, timestamp=None, comment_id=None):
        self.comment_id = comment_id if comment_id else str(uuid.uuid4())[:8]
        self.isbn = str(isbn)
        self.username = username
        self.content = content
        self.reply_to = reply_to          # 回复的评论ID
        self.reply_to_user = reply_to_user # 回复的目标用户名 (方便显示)
        self.likes = likes
        self.timestamp = timestamp if timestamp else get_current_time()

# ==========================================
# 2. 业务逻辑层 (Controller)
# ==========================================

class UserManager:
    def __init__(self):
        self.users = []
        self.load_users()
        if not any(u['role'] == 'admin' for u in self.users):
            self.register("admin", "admin123", "admin")

    def _hash_password(self, password):
        return hashlib.sha256(password.encode()).hexdigest()

    def load_users(self):
        if os.path.exists(USER_FILE):
            with open(USER_FILE, "r", encoding="utf-8") as f:
                self.users = json.load(f)

    def save_users(self):
        with open(USER_FILE, "w", encoding="utf-8") as f:
            json.dump(self.users, f, ensure_ascii=False, indent=4)

    def login(self, username, password):
        hashed_pw = self._hash_password(password)
        for user in self.users:
            if user["username"] == username and user["password"] == hashed_pw:
                return True, user
        return False, None

    def register(self, username, password, role="user"):
        if any(u['username'] == username for u in self.users):
            return False, "用户名已存在"
        self.users.append({
            "username": username, "password": self._hash_password(password),
            "role": role, "total_borrowed": 0, "ban_until": None, 
            "favorites": [],
            "messages": [] # v8.5 新增：消息中心
        })
        self.save_users()
        return True, "注册成功"
    
    def increment_borrow_count(self, username):
        for user in self.users:
            if user["username"] == username:
                user["total_borrowed"] = user.get("total_borrowed", 0) + 1
                self.save_users()
                break

    def toggle_favorite(self, username, isbn):
        for user in self.users:
            if user["username"] == username:
                if "favorites" not in user: user["favorites"] = []
                if isbn in user["favorites"]:
                    user["favorites"].remove(isbn)
                    self.save_users()
                    return True, "❌ 已取消收藏"
                else:
                    user["favorites"].append(isbn)
                    self.save_users()
                    return True, "❤️ 已加入收藏"
        return False, "用户错误"

    def get_favorites(self, username):
        for user in self.users:
            if user["username"] == username:
                return user.get("favorites", [])
        return []
    
    def check_is_banned(self, username):
        for user in self.users:
            if user["username"] == username and user.get("ban_until"):
                ban_time = datetime.strptime(user["ban_until"], "%Y-%m-%d %H:%M:%S")
                if datetime.now() < ban_time: return True, ban_time
                else:
                    user["ban_until"] = None
                    self.save_users()
        return False, None

    # --- v8.5 消息通知核心逻辑 ---
    def send_message(self, target_username, content, msg_type="system"):
        """发送消息给指定用户"""
        for user in self.users:
            if user["username"] == target_username:
                if "messages" not in user: user["messages"] = []
                user["messages"].append({
                    "id": str(uuid.uuid4())[:6],
                    "content": content,
                    "type": msg_type, # system, reply, return
                    "time": get_current_time(),
                    "read": False
                })
                self.save_users()
                return True
        return False

    def mark_all_read(self, username):
        for user in self.users:
            if user["username"] == username:
                if "messages" in user:
                    for m in user["messages"]: m["read"] = True
                self.save_users()

    def get_unread_count(self, username):
        for user in self.users:
            if user["username"] == username:
                return len([m for m in user.get("messages", []) if not m["read"]])
        return 0

class Library:
    def __init__(self):
        self.books = []
        self.load_data()

    def save_data(self):
        data = [{
            "title": b.title, "author": b.author, "isbn": b.isbn,
            "category": b.category, "description": b.description,
            "publisher": b.publisher, "pub_date": b.pub_date,
            "total_stock": b.total_stock, "current_stock": b.current_stock,
            "borrow_records": b.borrow_records, "reservations": b.reservations
        } for b in self.books]
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)

    def load_data(self):
        if os.path.exists(DATA_FILE):
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                raw_data = json.load(f)
                self.books = []
                for i in raw_data:
                    self.books.append(Book(
                        i["title"], i["author"], i["isbn"], i.get("category", "综合"),
                        i.get("description", ""), i.get("publisher", "未知"), 
                        i.get("pub_date", "2000-01-01"),
                        i.get("total_stock", 1), i.get("current_stock", 1),
                        i.get("borrow_records", []), i.get("reservations", [])
                    ))

    def add_book(self, title, author, isbn, category, description, publisher, pub_date, total_stock):
        isbn = str(isbn).strip()
        for book in self.books:
            if book.isbn == isbn: return False, f"⚠️ ISBN {isbn} 已存在！"
        new_book = Book(title, author, isbn, category, description, publisher, pub_date, total_stock, total_stock)
        self.books.append(new_book)
        self.save_data()
        return True, f"✅ 《{title}》入库成功！"

    def borrow_book(self, isbn, username):
        target = next((b for b in self.books if b.isbn == isbn), None)
        if not target: return False, "❌ 查无此书"
        
        if target.current_stock <= 0: return False, "🚫 库存不足。"
        
        for record in target.borrow_records:
            if record['username'] == username: return False, "🚫 不可重复借阅。"

        target.current_stock -= 1
        new_record = {"username": username, "borrow_date": get_current_time(), "renew_count": 0}
        target.borrow_records.append(new_record)
        
        # 如果该用户之前预约了，从预约列表移除
        if username in target.reservations:
            target.reservations.remove(username)
            
        self.save_data()
        return True, "🎉 借阅成功！"

    def return_book(self, isbn, username):
        target = next((b for b in self.books if b.isbn == isbn), None)
        if not target: return False, "❌ 查无此书"
        
        record_to_remove = next((r for r in target.borrow_records if r['username'] == username), None)
        if not record_to_remove: return False, "🚫 未找到借阅记录"

        target.borrow_records.remove(record_to_remove)
        target.current_stock += 1
        
        msg = "✅ 归还成功！"
        
        # v8.5: 还书后，检查预约队列，通知第一个人
        if target.reservations:
            first_user = target.reservations[0]
            # 这里我们需要调用 UserMgr 来发消息，但在 Logic 层最好解耦。
            # 简化起见，我们在 UI 层或通过回调处理，或者在这里临时实例化（不推荐），
            # 最佳实践是将消息发送放在 UI 层调用。
            # 为了方便，我们在 return_book 返回一个 notify_target
            notify_target = first_user
        else:
            notify_target = None
            
        self.save_data()
        return True, msg, notify_target

    def reserve_book(self, isbn, username):
        """v8.5 新增：预约功能"""
        target = next((b for b in self.books if b.isbn == isbn), None)
        if not target: return False, "❌ 查无此书"
        
        if target.current_stock > 0:
            return False, "⚡ 书籍目前有库存，请直接借阅！"
        
        if username in target.reservations:
            return False, "🚫 您已经预约过了，请耐心等待。"
            
        target.reservations.append(username)
        self.save_data()
        return True, f"📅 预约成功！您排在第 {len(target.reservations)} 位。"

    def cancel_reservation(self, isbn, username):
        target = next((b for b in self.books if b.isbn == isbn), None)
        if target and username in target.reservations:
            target.reservations.remove(username)
            self.save_data()
            return True, "✅ 预约已取消"
        return False, "❌ 取消失败"

    def renew_book(self, isbn, username):
        target = next((b for b in self.books if b.isbn == isbn), None)
        if not target: return False, "❌ 查无此书"
        
        # 如果有人预约，禁止续借
        if target.reservations:
            return False, "🚫 该书已有同学预约，无法续借，请按时归还。"

        for record in target.borrow_records:
            if record['username'] == username:
                if record['renew_count'] >= MAX_RENEW_COUNT: return False, "🚫 超过续借次数限制"
                record['renew_count'] += 1
                self.save_data()
                return True, "✅ 续借成功"
        return False, "🚫 您未借阅此书"

    def edit_book_info(self, old_isbn, new_info_dict):
        target = next((b for b in self.books if b.isbn == old_isbn), None)
        if not target: return False, "❌ 找不到该书"
        
        # 逐个更新所有字段
        if 'isbn' in new_info_dict: target.isbn = new_info_dict['isbn']
        if 'title' in new_info_dict: target.title = new_info_dict['title']
        if 'author' in new_info_dict: target.author = new_info_dict['author']
        if 'publisher' in new_info_dict: target.publisher = new_info_dict['publisher']
        if 'pub_date' in new_info_dict: target.pub_date = new_info_dict['pub_date']
        if 'category' in new_info_dict: target.category = new_info_dict['category']
        if 'description' in new_info_dict: target.description = new_info_dict['description']
        
        # 库存特殊处理：修改总库存时，同步调整当前库存
        if 'total_stock' in new_info_dict:
            diff = int(new_info_dict['total_stock']) - target.total_stock
            target.total_stock += diff
            target.current_stock += diff
        
        self.save_data()
        return True, "✅ 图书信息更新成功！"

class CommentManager:
    def __init__(self):
        self.comments = []
        self.load_comments()

    def add_comment(self, isbn, username, content, reply_to=None, reply_to_user=None):
        new_comment = Comment(isbn, username, content, reply_to, reply_to_user)
        self.comments.append(new_comment.__dict__)
        self.save_comments()
        return True, new_comment

    def delete_comment(self, comment_id):
        target = next((c for c in self.comments if c['comment_id'] == comment_id), None)
        if target:
            self.comments.remove(target)
            self.save_comments()
            return True, target # 返回被删除的评论对象以便通知
        return False, None

    def like_comment(self, comment_id):
        for c in self.comments:
            if c['comment_id'] == comment_id:
                c['likes'] += 1
                self.save_comments()
                return True
        return False

    def get_comments_by_isbn(self, isbn):
        return sorted([c for c in self.comments if c['isbn'] == isbn], 
                      key=lambda x: x['timestamp'], reverse=True)

    def save_comments(self):
        with open(COMMENT_FILE, "w", encoding="utf-8") as f:
            json.dump(self.comments, f, ensure_ascii=False, indent=4)

    def load_comments(self):
        if os.path.exists(COMMENT_FILE):
            with open(COMMENT_FILE, "r", encoding="utf-8") as f:
                self.comments = json.load(f)

# ==========================================
# 3. 前端界面层 (Streamlit UI)
# ==========================================

st.set_page_config(page_title=SYSTEM_NAME, page_icon="🏫", layout="wide")

if 'lib' not in st.session_state: st.session_state.lib = Library()
if 'user_mgr' not in st.session_state: st.session_state.user_mgr = UserManager()
if 'cmt_mgr' not in st.session_state: st.session_state.cmt_mgr = CommentManager()
if 'logged_in' not in st.session_state: st.session_state.logged_in = False
if 'page_mode' not in st.session_state: st.session_state.page_mode = 'list'
if 'viewing_isbn' not in st.session_state: st.session_state.viewing_isbn = None
if 'reply_to_id' not in st.session_state: st.session_state.reply_to_id = None
if 'reply_to_user' not in st.session_state: st.session_state.reply_to_user = None

def go_to_detail(isbn):
    st.session_state.page_mode = 'detail'
    st.session_state.viewing_isbn = isbn
    st.rerun()

def go_to_list():
    st.session_state.page_mode = 'list'
    st.session_state.viewing_isbn = None
    st.rerun()

# --- 登录注册页 ---
if not st.session_state.logged_in:
    st.markdown(f"<h1 style='text-align: center;'>{SYSTEM_NAME}</h1>", unsafe_allow_html=True)
    c1, c2, c3 = st.columns([1, 1.5, 1])
    with c2:
        tab1, tab2 = st.tabs(["🔐 登录", "📝 注册"])
        with tab1:
            u = st.text_input("用户名", key="l_u")
            p = st.text_input("密码", type="password", key="l_p")
            if st.button("登录", type="primary", use_container_width=True):
                s, d = st.session_state.user_mgr.login(u, p)
                if s:
                    st.session_state.logged_in = True
                    st.session_state.user_info = d
                    st.success("登录成功"); time.sleep(0.5); st.rerun()
                else: st.error("账号或密码错误")
        with tab2:
            nu = st.text_input("新用户名", key="r_u")
            np1 = st.text_input("设置密码", type="password", key="r_p1")
            np2 = st.text_input("确认密码", type="password", key="r_p2")
            if st.button("注册", use_container_width=True):
                if np1 != np2: st.error("两次密码不一致")
                else:
                    valid, msg = validate_password(np1)
                    if valid:
                        s, m = st.session_state.user_mgr.register(nu, np1)
                        if s: st.success(m)
                        else: st.error(m)
                    else: st.error(msg)
    # st.info("💡 管理员测试：admin / admin123")

else:
    # --- 主界面 ---
    user = st.session_state.user_info
    username = user["username"]
    role = user["role"]
    lib = st.session_state.lib
    user_mgr = st.session_state.user_mgr
    cmt_mgr = st.session_state.cmt_mgr

    # 获取未读消息数
    unread_count = user_mgr.get_unread_count(username)
    msg_badge = f" ({unread_count})" if unread_count > 0 else ""

    with st.sidebar:
        st.title("📚 浙工大图书馆")
        st.write(f"Hello, **{username}**")
        if role == 'admin': st.badge("管理员")
        
        menu_options = ["📚 图书大厅", f"🏠 个人中心{msg_badge}", "🏆 借阅风云榜", "📊 数据大屏"]
        if role == 'admin': menu_options.append("👑 管理员后台")
        
        selected_menu = st.radio("导航", menu_options)
        
        if 'last_menu' not in st.session_state or st.session_state.last_menu != selected_menu:
            st.session_state.page_mode = 'list'
            st.session_state.last_menu = selected_menu

        st.divider()
        if st.button("退出登录"):
            st.session_state.logged_in = False
            st.rerun()

# --- 开发者署名区 ---
        st.markdown("---") # 分割线
        
        # 使用折叠面板，既不占地又显得专业
        with st.expander("ℹ️ 关于开发者 & 版本"):
            st.caption(f"**系统版本**: v8.5")
            st.caption("**开发者**: 张至锴 (浙江工业大学 管理学院)&Gemini") 
            st.caption("**开发软件&技术**: VScode&Python + Streamlit")
            st.caption("**所属机构**: 浙江工业大学管理学院")
            st.caption("© 2025 All Rights Reserved")
            st.caption("**联系开发者**: 2792194709@qq.com")

    # ========================================================
    # 📚 图书大厅
    # ========================================================
    if "📚 图书大厅" in selected_menu:
        
        if st.session_state.page_mode == 'detail' and st.session_state.viewing_isbn:
            book = next((b for b in lib.books if b.isbn == st.session_state.viewing_isbn), None)
            if book:
                if st.button("⬅️ 返回大厅"): go_to_list()
                
                c1, c2 = st.columns([2, 1])
                with c1:
                    st.title(book.title)
                    st.markdown(f"**作者**: {book.author} | **出版社**: {book.publisher} | **出版时间**: {book.pub_date}")
                    st.markdown(f"**ISBN**: {book.isbn} | **分类**: {book.category}")
                    st.caption(f"当前库存: {book.current_stock} / {book.total_stock}")
                    st.progress(book.current_stock / book.total_stock if book.total_stock > 0 else 0)
                    st.markdown("### 📖 内容简介")
                    st.info(book.description)
                
                with c2:
                    st.markdown("### ⚡ 操作区")
                    is_borrowed = any(r['username'] == username for r in book.borrow_records)
                    
                    if is_borrowed:
                        st.warning("您正在借阅此书")
                    elif book.current_stock <= 0:
                        st.error("暂时无货")
                        # v8.5 新增：预约按钮
                        if username in book.reservations:
                            st.success("✅ 已在预约队列中")
                        else:
                            if st.button("📅 预约此书", type="primary", use_container_width=True):
                                s, m = lib.reserve_book(book.isbn, username)
                                if s: st.success(m); time.sleep(1); st.rerun()
                                else: st.error(m)
                    else:
                        if st.button("📚 立即借阅", type="primary", use_container_width=True):
                            is_banned, _ = user_mgr.check_is_banned(username)
                            if is_banned: st.error("账号封禁中")
                            else:
                                s, m = lib.borrow_book(book.isbn, username)
                                if s: 
                                    user_mgr.increment_borrow_count(username)
                                    st.balloons(); st.success(m); time.sleep(1); st.rerun()
                                else: st.error(m)
                    
                    favs = user_mgr.get_favorites(username)
                    is_fav = book.isbn in favs
                    btn_label = "❤️ 取消收藏" if is_fav else "🤍 加入收藏"
                    if st.button(btn_label, use_container_width=True):
                        s, m = user_mgr.toggle_favorite(username, book.isbn)
                        st.success(m); st.rerun()

                st.divider()
                st.markdown("### 💬 书友评论区")
                
                with st.form("cmt_form"):
                    reply_prefix = f"@{st.session_state.reply_to_user} " if st.session_state.reply_to_user else ""
                    reply_hint = f"回复 {st.session_state.reply_to_user}..." if st.session_state.reply_to_user else "写下你的想法..."
                    
                    new_cmt_raw = st.text_area("发表评论 (限200字)", placeholder=reply_hint, max_chars=200)
                    submitted = st.form_submit_button("🚀 发送")
                    
                    if submitted and new_cmt_raw:
                        # 组合内容，带上前缀
                        final_content = reply_prefix + new_cmt_raw
                        s, new_obj = cmt_mgr.add_comment(book.isbn, username, final_content, st.session_state.reply_to_id, st.session_state.reply_to_user)
                        if s: 
                            # v8.5 通知逻辑: 如果是回复，通知对方
                            if st.session_state.reply_to_user:
                                msg_content = f"用户 {username} 在《{book.title}》评论区回复了你：{new_cmt_raw[:20]}..."
                                user_mgr.send_message(st.session_state.reply_to_user, msg_content, "reply")
                            
                            st.session_state.reply_to_id = None 
                            st.session_state.reply_to_user = None
                            st.success("发布成功"); time.sleep(0.5); st.rerun()

                comments = cmt_mgr.get_comments_by_isbn(book.isbn)
                if not comments: st.caption("暂无评论")
                else:
                    for c in comments:
                        with st.container(border=True):
                            # v8.5 评论详情优化
                            c_head, c_btn = st.columns([8, 1])
                            header_html = f"**{c['username']}** <span style='color:grey;font-size:0.8em'>{c['timestamp']}</span>"
                            c_head.markdown(header_html, unsafe_allow_html=True)
                            
                            # 显示回复上下文
                            if c.get('reply_to_user'):
                                c_head.info(f"↪️ 回复 @{c['reply_to_user']}")

                            st.write(c['content'])
                            
                            b1, b2 = st.columns([1, 8])
                            if b1.button(f"👍 {c['likes']}", key=f"lk_{c['comment_id']}"):
                                cmt_mgr.like_comment(c['comment_id']); st.rerun()
                            
                            if b2.button("↩️ 回复", key=f"rp_{c['comment_id']}"):
                                st.session_state.reply_to_id = c['comment_id']
                                st.session_state.reply_to_user = c['username']
                                st.toast(f"正在回复: {c['username']}")
            else: st.error("数据错误"); st.button("返回", on_click=go_to_list)

        else:
            st.title("📚 浙工大图书大厅")
            c1, c2 = st.columns([3, 1])
            search_q = c1.text_input("🔍 搜索", placeholder="书名/作者")
            cats = ["全部"] + list(set(b.category for b in lib.books))
            cat_filter = c2.selectbox("分类", cats)

            filtered = []
            for b in lib.books:
                if search_q and (search_q not in b.title and search_q not in b.author): continue
                if cat_filter != "全部" and b.category != cat_filter: continue
                filtered.append(b)

            for book in filtered:
                with st.container(border=True):
                    c1, c2, c3 = st.columns([4, 2, 1])
                    c1.markdown(f"#### {book.title}")
                    c1.caption(f"{book.author} | {book.publisher}")
                    c2.caption(f"{book.category}")
                    if book.current_stock > 0: c2.success(f"库存: {book.current_stock}")
                    else: c2.error("暂时缺货")
                    if c3.button("👀 详情", key=f"v_{book.isbn}", use_container_width=True):
                        go_to_detail(book.isbn)

    # ========================================================
    # 🏠 个人中心 (含消息与预约)
    # ========================================================
    elif "🏠 个人中心" in selected_menu:
        st.title("🏠 个人中心")
        
        # v8.5 新增：消息与预约 Tab
        t1, t2, t3, t4 = st.tabs(["🔔 消息中心", "📖 在借书籍", "📅 我的预约", "❤️ 我的收藏"])
        
        with t1:
            st.subheader("消息通知")
            msgs = [m for m in user.get("messages", [])]
            unread_msgs = [m for m in msgs if not m["read"]]
            
            c_a, c_b = st.columns([1, 5])
            if c_a.button("全部已读"):
                user_mgr.mark_all_read(username)
                st.rerun()
            
            if not msgs: st.info("暂无消息")
            else:
                # 倒序显示，最新的在前面
                for m in reversed(msgs):
                    bg_color = "#f0f2f6" if m["read"] else "#e6f3ff" # 未读显示淡蓝色
                    border_color = "red" if not m["read"] else "grey"
                    icon = "🔔"
                    if m['type'] == 'reply': icon = "💬"
                    elif m['type'] == 'return': icon = "📗"
                    elif m['type'] == 'admin': icon = "👮"
                    
                    with st.container():
                        st.markdown(f"""
                        <div style="background-color:{bg_color}; padding:10px; border-radius:5px; border-left: 5px solid {border_color}; margin-bottom:10px">
                            <small>{m['time']}</small><br>
                            <b>{icon} {m['content']}</b>
                        </div>
                        """, unsafe_allow_html=True)

        with t2:
            borrowed_books = []
            for b in lib.books:
                for r in b.borrow_records:
                    if r['username'] == username: borrowed_books.append((b, r))
            
            if not borrowed_books: st.info("没有在借书籍")
            for b, r in borrowed_books:
                with st.container(border=True):
                    c1, c2 = st.columns([4, 1])
                    c1.subheader(b.title)
                    c1.caption(f"借阅时间: {r['borrow_date']}")
                    if c2.button("归还", key=f"ret_{b.isbn}"):
                        s, m, notify_user = lib.return_book(b.isbn, username)
                        if s: 
                            st.success(m)
                            # v8.5: 归还通知预约者
                            if notify_user:
                                msg_c = f"你好！你预约的书籍《{b.title}》刚刚有人归还了，现在有库存了，快去借阅吧！"
                                user_mgr.send_message(notify_user, msg_c, "return")
                                st.toast(f"已通知预约用户 {notify_user}")
                            time.sleep(1); st.rerun()
                        else: st.error(m)

        with t3:
            # 查找我的预约
            my_reservations = [b for b in lib.books if username in b.reservations]
            if not my_reservations: st.info("没有正在预约的书籍")
            else:
                for b in my_reservations:
                    with st.container(border=True):
                        c1, c2 = st.columns([4, 1])
                        c1.markdown(f"**{b.title}**")
                        # 计算排队位置
                        rank = b.reservations.index(username) + 1
                        c1.info(f"排队位置: 第 {rank} 位 / 共 {len(b.reservations)} 人")
                        if c2.button("取消预约", key=f"cx_{b.isbn}"):
                            lib.cancel_reservation(b.isbn, username)
                            st.rerun()

        with t4:
            favs = user_mgr.get_favorites(username)
            if not favs: st.info("收藏夹为空")
            for isbn in favs:
                b = next((x for x in lib.books if x.isbn == isbn), None)
                if b:
                    with st.container(border=True):
                        c1, c2 = st.columns([4, 1])
                        c1.markdown(f"**{b.title}**")
                        if c2.button("去借阅", key=f"fgo_{b.isbn}"): go_to_detail(b.isbn)

    # ========================================================
    # 👑 管理员后台
    # ========================================================
    elif "👑 管理员后台" in selected_menu:
        st.title("👑 管理员后台")
        at1, at2 = st.tabs(["✏️ 图书管理", "💬 评论管理"])
        
        with at1:
            # 1. 选择书籍
            # 生成下拉列表，格式为: 书名 (ISBN)
            book_titles = [f"{b.title} ({b.isbn})" for b in lib.books]
            sel = st.selectbox("🔍 请选择要编辑的书籍", book_titles)
            
            if sel:
                # 解析出当前选中的 ISBN
                current_isbn = sel.split("(")[-1].strip(")")
                # 获取书籍对象
                tb = next((b for b in lib.books if b.isbn == current_isbn), None)
                
                if tb:
                    st.markdown("---")
                    with st.form("ed_bk"):
                        # 使用两列布局，更紧凑
                        c1, c2 = st.columns(2)
                        
                        # 第一行
                        n_title = c1.text_input("书名", tb.title)
                        n_auth = c2.text_input("作者", tb.author)
                        
                        # 第二行
                        n_isbn = c1.text_input("ISBN (慎改)", tb.isbn, help="修改ISBN可能会影响关联的评论")
                        n_cat = c2.text_input("分类", tb.category) # 也可以改成selectbox
                        
                        # 第三行
                        n_pub = c1.text_input("出版社", tb.publisher)
                        n_date = c2.text_input("出版时间", tb.pub_date)
                        
                        # 第四行：库存与简介
                        n_stock = st.number_input("总库存", value=tb.total_stock, min_value=0, help="增加总库存会自动增加当前库存")
                        n_desc = st.text_area("内容简介", tb.description, height=150)
                        
                        # 提交按钮
                        if st.form_submit_button("💾 保存所有修改", type="primary"):
                            # 封装所有字段
                            info_dict = {
                                "isbn": n_isbn,
                                "title": n_title,
                                "author": n_auth,
                                "publisher": n_pub,
                                "pub_date": n_date,
                                "category": n_cat,
                                "total_stock": n_stock,
                                "description": n_desc
                            }
                            # 调用后端更新
                            success, msg = lib.edit_book_info(current_isbn, info_dict)
                            if success:
                                st.success(msg)
                                time.sleep(1)
                                st.rerun() # 刷新页面显示最新信息
                            else:
                                st.error(msg)

        with at2:
            all_cmts = st.session_state.cmt_mgr.comments
            if not all_cmts: st.info("无评论")
            else:
                for c in all_cmts:
                    c1, c2 = st.columns([5, 1])
                    c1.text(f"[{c['username']}] {c['content'][:50]}...")
                    if c2.button("删除", key=f"d_{c['comment_id']}"):
                        s, del_c = st.session_state.cmt_mgr.delete_comment(c['comment_id'])
                        if s and del_c:
                            # v8.5: 删除通知
                            user_mgr.send_message(del_c['username'], f"管理员删除了你在 ISBN:{del_c['isbn']} 下的评论", "admin")
                            st.rerun()

    # ========================================================
    # 其他页面保持不变
    # ========================================================
    elif "📊 数据大屏" in selected_menu:
        st.title("📊 运营数据")
        # (保持 v8.0 的图表代码)
        cat_counts = {}
        for b in lib.books: cat_counts[b.category] = cat_counts.get(b.category, 0) + 1
        df = pd.DataFrame(list(cat_counts.items()), columns=['分类', '数量'])
        st.altair_chart(alt.Chart(df).mark_bar().encode(
            x='数量', y=alt.Y('分类', sort='-x', axis=alt.Axis(titleAngle=0))
        ), use_container_width=True)

    elif "🏆 借阅风云榜" in selected_menu:
        st.title("🏆 借阅风云榜")
        # (保持 v8.0 的图表代码)
        users = sorted(user_mgr.users, key=lambda x: x.get('total_borrowed', 0), reverse=True)[:10]
        df = pd.DataFrame({"用户": [u['username'] for u in users], "借阅量": [u.get('total_borrowed', 0) for u in users]})
        st.altair_chart(alt.Chart(df).mark_bar().encode(
            x='借阅量', y=alt.Y('用户', sort='-x', axis=alt.Axis(titleAngle=0))
        ), use_container_width=True)