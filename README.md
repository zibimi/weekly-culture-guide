# 放映与现场 / Pacific Northwest Culture Guide

纯静态 HTML / CSS / JavaScript，无服务端、构建步骤、API token 或第三方依赖。可以放到 GitHub Pages。

## 部署
1. 创建 public 仓库，例如 `weekly-culture-guide`，确认仓库名称及所有者。
2. 将本压缩包中的文件（不是外层文件夹）上传到仓库的 `main` 分支根目录。
3. GitHub 仓库 Settings → Pages → Build and deployment → Deploy from a branch → main / (root) → Save。
4. 等待 Pages 部署成功，访问 Settings → Pages 中显示的 URL。例如 `https://zibimi.github.io/weekly-culture-guide/`（仅为预期地址，实际以 GitHub 为准）。

## 每周更新
- 以 Pacific time 每周一开始，生成下一期 `data/YYYY-MM-DD.json`。
- 参考现有测试期 JSON：每期有 id、label、start、end、notice、coverage、events。
- 每个真实节目独立一项：id 不重复；city 为 seattle/vancouver；category 为 music/stage/commercial/arthouse；title/titleZh；venue/cityName；start/end；description；ticketUrl/sourceUrl/sourceName；可选 type/tags/image/imageAlt/price/dates/song/verification。
- dates 为实际场次列表（仅已核实日期和时刻）。若只有演出期而没有精确场次，应明确标注，不能声称每一天都有演出。
- image 为核实且适合网页使用的 HTTPS 图片 URL，可省略；不可将类型示意当作真实海报。音乐 song 为代表作名称与合法音乐平台链接，不在网站内自行托管音乐。
- 在 `data/issues.json` 中将新一期加到 issues 数组开头，修改 latest 为新一期 id；旧 JSON 保留。每周只更新这些数据文件，网站不必重做。
- 可通过 `?issue=2026-12-28` 直达历史期。
- 正式报告先逐个场馆检查，避免遗漏小众剧团、音乐场地和独立影院。覆盖两地区、四分类。不用表格或地图；排除印度电影；SIFF/VIFF 特别关注。注明排片未发布、不可访问或尚待核实的来源。
- 2026-12-28 期已更新为扩展版；请阅读当期覆盖说明，避免把部分核查当作完整目录。

## 本地预览
运行 `python -m http.server 8000`，访问 `http://localhost:8000/`。另外提供了无需服务器的独立预览 HTML，双击即可打开。

## 自动化 Skill

维护流程保存在 [weekly-culture-guide](.agents/skills/weekly-culture-guide/SKILL.md)。在支持 Agent Skills 的环境中可使用 `$weekly-culture-guide` 生成并发布周刊。配套场馆检索清单、数据格式和离线校验脚本均在该目录内。每次更新先验证数据，再提交一期 JSON，最后更新期刊索引。
