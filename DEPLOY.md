# 公网部署说明

本项目已经支持部署为公网 Flask Web 服务。部署后，所有人都可以通过公开 URL 使用网页回测。

## 推荐方式：Render

1. 把整个 `a_share_t_backtester` 项目上传到 GitHub 仓库。
2. 打开 Render，创建 `New > Web Service`，连接该 GitHub 仓库。
3. 使用以下配置：

```text
Build Command: pip install -r requirements.txt
Start Command: gunicorn web_app:app --bind 0.0.0.0:$PORT
```

4. 在 Environment Variables 里设置：

```text
TUSHARE_TOKEN=你的 Tushare Pro Token
```

5. 部署完成后，Render 会给一个公网 URL，例如：

```text
https://your-service-name.onrender.com
```

## 数据源建议

公网版本建议默认使用 `auto` 数据源：

- 先读服务器本地缓存；
- 有 `TUSHARE_TOKEN` 时优先用 Tushare；
- Tushare 不可用时再尝试 AKShare。

注意：免费 PaaS 的本地磁盘可能不是永久存储，服务重启后 `data_cache/` 可能丢失。稳定生产环境建议使用持久磁盘、对象存储或数据库缓存。

## Docker 部署

也可以用 Docker 部署：

```bash
docker build -t a-share-t-backtester .
docker run -p 8000:8000 -e TUSHARE_TOKEN="你的Token" a-share-t-backtester
```

访问：

```text
http://localhost:8000
```

## 安全提醒

- 不要把真实 `TUSHARE_TOKEN` 写进代码或提交到 GitHub。
- 公网开放后，任何人都可能消耗你的 Tushare API 配额。
- 本项目仅用于研究和回测，不构成投资建议。
