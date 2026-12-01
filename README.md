> 本地环境准备见 [RUNNING.md](RUNNING.md)。当前执行环境不提供 Docker，不要先尝试 `docker compose`。

# 壁画数字片库发布台

展馆数字修复编辑用它处理含遮盖和复原编辑的壁画图块记录，取得通过接缝核验的缩放片库发布凭据。先按版次合并分块编辑，再按坐标构建空间索引，缺失关键接缝会冻结上线。

## 启动与演示

```bash
docker compose up -d --build --wait
docker compose exec -T app python -m mural_tiles.cli build-tiles --summary
docker compose exec -T app python -m mural_tiles.cli build-tiles --case exception --summary
docker compose exec -T app python -m mural_tiles.cli inspect restoration_edits
docker compose exec -T app pytest -q
```

- 接口文档 `http://127.0.0.1:18290/docs`
- 工作台 `http://127.0.0.1:18290/`

调用 `/api/scenarios/regular` 或 `/api/scenarios/exception` 取业务单据，将其中的 `values` 原样 POST 到 `/api/run`。单独执行阶段时，可在接口文档里查看阶段契约。

CLI 的 `--input` 支持 JSON 文件与标准输入 `-`。`--stop-at` 可以在任一阶段停算。可将完整输出保存到文件，再执行 `verify <决策单路径> --input <原单据路径>` 核对。

运行 `compare <原单据路径> <修订单据路径>` 可以得到变更阶段和业务交接动作。HTTP 可将两份单据作为 `original` 和 `amendment` 提交给 `/api/compare`。

`POST /api/library/publish` 把裁决切换图册的单据发布到片库索引；`POST /api/library/query` 以 `frame` + `batch` 框选逐批检索已发布图块，凭 `cursor` 续翻，索引更新后旧翻页入口失效（410）。工作台首页可直接框选体验，`GET /api/library` 查看片库版次。

[业务规格](docs/SPEC.md)
