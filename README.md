# 📚 浙江工业大学图书管理系统 (ZJUT Library System) v8.5

[![Streamlit App](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](这里填你的Streamlit部署链接)
![Python](https://img.shields.io/badge/Python-3.9%2B-blue)
![License](https://img.shields.io/badge/License-MIT-green)

## 📖 项目简介

这是一个基于 Python 和 Streamlit 开发的全栈式图书管理系统。从最初的借还脚本演进至 v8.5 版本，现已成为一个集**图书管理、读者社区、数据决策**于一体的现代化 Web 应用。

本项目旨在解决传统图书管理系统交互陈旧、缺乏社交属性的问题，特别针对高校场景进行了深度定制。

🔗 **在线演示**: [点击这里体验系统](这里填你的Streamlit部署链接)

## ✨ 核心功能

### 1. 📚 图书大厅 (Book Hall)
- **详情页路由**：实现了从列表到详情页的无缝跳转。
- **库存管理**：支持多本库存管理，实时显示剩余库存。
- **社交互动**：
    - 📝 用户可对书籍发表评论，支持长文折叠。
    - 💬 支持评论回复与点赞功能。
    - ❤️ 收藏夹功能。

### 2. 🏠 个人中心 (User Center)
- **消息通知**：独创的消息闭环系统（预约到货通知、评论回复通知）。
- **借阅管理**：查看在借书籍、历史借阅记录。
- **预约排队**：当库存为 0 时触发预约，归还时自动锁定给排队首位的用户。

### 3. 👑 管理员后台 (Admin Dashboard)
- **全字段编辑**：可修改书名、ISBN、出版社、库存、简介等所有信息。
- **用户协助**：管理员可协助用户强制还书。
- **内容审核**：可删除违规评论。

### 4. 📊 数据驾驶舱 (Data Visualization)
- 基于 Altair 的交互式图表。
- 实时展示馆藏分布、热门作者、借阅风云榜。

## 🛠️ 技术栈

- **前端/框架**: Streamlit
- **编程语言**: Python
- **数据处理**: Pandas
- **可视化**: Altair
- **数据存储**: JSON (轻量级文件数据库)
- **加密安全**: SHA256 密码哈希校验

## 🚀 如何在本地运行

如果你想在本地部署该项目，请按以下步骤操作：

1. **克隆仓库**
   ```bash
   git clone [https://github.com/你的用户名/zjut-library.git](https://github.com/你的用户名/zjut-library.git)
   cd zjut-library
