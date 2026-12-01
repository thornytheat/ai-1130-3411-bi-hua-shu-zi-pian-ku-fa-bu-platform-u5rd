# 壁画数字片库发布台 · 业务规格

先按版次合并分块编辑，再按坐标构建空间索引，缺失关键接缝会冻结上线。

展馆数字修复编辑使用 `result.decision` 处理含遮盖和复原编辑的壁画图块记录。最终交付为通过接缝核验的缩放片库发布凭据。

有效请求的业务拒绝在结果体保留原因与交接动作。格式错误返回 422。输入时间使用样例所列业务日序或相对分钟，窗口结束点采用各阶段声明的比较方式。运行凭证按规范化 UTF-8 JSON 计算摘要，可用 `verify` 核对。

## 决策阶段

### restoration_edits

只处理目标版次内的修复编辑。相同图块同版多种编辑标为争议。

输入字段 `edits`、`edition`。
  
对账字段 `tiles.1.id`、`sealed_tiles`、`tile_conflicts`。

### tile_geometry

验证图块坐标的边框和唯一性，重复坐标一并隔离避免盖图。

输入字段 `tiles`、`width`、`height`。
  
对账字段 `geometry.2.id`、`geometry_rejects`。

### wall_quadrants

将壁画地址编码为象限路径，公开坐标、图块版次和索引中可选的父路径。

输入字段 `geometry`、`width`、`height`。
  
对账字段 `indexed_tiles.0.address`、`indexed_tiles.2.address`、`zoom_levels`。

### seam_inspection

检查策展交接中每条接缝的两个图块是否同时存在、相邻并且边线编码一致。

输入字段 `indexed_tiles`、`required`。
  
对账字段 `seams.0.status`、`seams.0.right`。

### mural_release

版本满足画布、接缝和修复争议条件时才发布，冻结时注明沿用的图册。

输入字段 `indexed_tiles`、`seams`、`geometry_rejects`、`tile_conflicts`、`edition`、`previous`。
  
对账字段 `decision`、`handoff.active_edition`、`handoff.seams.0.status`。

## 片库检索

`mural_release` 裁决切换图册时，发布台把图册清单写入当前片库索引，工作台按框选区域逐批检索已发布图块。

- `POST /api/library/publish`：运行业务单据；裁决切换图册时替换片库，内容有变化才推进索引版次。
- `POST /api/library/query`：输入 `frame`（框选区域）、`batch`（每批数量）与可选 `cursor`，按象限地址序返回一批图块。
- `GET /api/library`：当前片库版次、图幅与图块数。

片库未变时，相同输入重试取下一批，结果保持一致；翻完时框内图块各出现一次。修复编辑挪动图块并发布后，新检索只在新位置命中。索引更新后，旧版次签发的翻页入口失效（`CURSOR_EXPIRED`，410），被遮盖撤下的图块不再可读；输入与翻页入口不一致返回 `CURSOR_MISMATCH`，入口损坏返回 `CURSOR_INVALID`。
