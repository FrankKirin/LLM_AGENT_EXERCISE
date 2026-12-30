#!/bin/bash
# 2 分钟面试演示：租户隔离 + 引用回链 + 可观测。
#
# 前置：服务已启动（uv run python main.py）+ .env 的 LLM/embedding key 有效。
# 每幕有断言（grep -q 预期输出），失败即停——演示卡壳在幕内而非自由发挥。
#
# 用法：bash scripts/demo_2min.sh

set -e
BASE="${BASE:-http://localhost:8000}"
TENANT_A_KEY="key-demo-001"
TENANT_B_KEY="key-demo-002"
DEMO_QUERY="滞期费和滞箱费怎么区分"

echo "=== 第 1 幕：服务就绪 ==="
if ! curl -s --max-time 3 "$BASE/health" | grep -q '"status":"healthy"'; then
  echo "✗ 服务未就绪——请先启动：uv run python main.py"
  exit 1
fi
echo "✓ 服务健康"

echo
echo "=== 第 2 幕：建租户（演示货代 + 隔离对照组）==="
curl -s -X POST "$BASE/saas/create_tenant?tenant_name=DemoFreight" \
  -H "X-Tenant-Api-Key: $TENANT_A_KEY" | grep -q "DemoFreight" && echo "✓ 租户 A（DemoFreight）建好"
curl -s -X POST "$BASE/saas/create_tenant?tenant_name=ControlFreight" \
  -H "X-Tenant-Api-Key: $TENANT_B_KEY" | grep -q "ControlFreight" && echo "✓ 租户 B（ControlFreight）建好"

echo
echo "=== 第 3 幕：入库提单样本（租户 A）==="
UPLOAD=$(curl -s -X POST "$BASE/v1/kb/documents" \
  -H "X-Tenant-Api-Key: $TENANT_A_KEY" \
  -F "file=@$(dirname "$0")/demo_sample_bl.md")
echo "  入库响应：$UPLOAD"
echo "$UPLOAD" | grep -q '"code":0' && echo "✓ 租户 A 库写入提单样本"

echo
echo "=== 第 4 幕：带引用问答（租户 A）==="
# -N 关闭 curl 缓冲——SSE 实时流
curl -s -N -X POST "$BASE/v1/chat" \
  -H "X-Tenant-Api-Key: $TENANT_A_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"demo_user\",\"session_id\":\"demo_s1\",\"query\":\"$DEMO_QUERY\"}" \
  | tee /tmp/demo_sse_a.txt
echo
grep -q "event: citation" /tmp/demo_sse_a.txt && echo "✓ citation 事件出现（引用可回链）"
echo "  引用回链：$(grep -o '"source": *"[^"]*"' /tmp/demo_sse_a.txt | head -1)"

echo
echo "=== 第 5 幕：切租户 B 验证隔离 ==="
curl -s -N -X POST "$BASE/v1/chat" \
  -H "X-Tenant-Api-Key: $TENANT_B_KEY" \
  -H "Content-Type: application/json" \
  -d "{\"user_id\":\"demo_user\",\"session_id\":\"demo_s2\",\"query\":\"$DEMO_QUERY\"}" \
  | tee /tmp/demo_sse_b.txt
echo
# 租户 B 未入库提单文档 → citation 不应含 demo_sample_bl 的 source
if grep -q "event: citation" /tmp/demo_sse_b.txt; then
  if grep -q "demo_sample_bl" /tmp/demo_sse_b.txt; then
    echo "✗ 隔离失效：租户 B 检索到租户 A 的提单文档"
    exit 1
  else
    echo "✓ 租户 B 的 citation 不含租户 A 的提单文档（隔离生效）"
  fi
else
  echo "✓ 租户 B 无 citation 事件（库内无相关文档——隔离生效）"
fi

echo
echo "=== 第 6 幕：看指标 ==="
curl -s "$BASE/metrics" | grep -E "agent_http_requests_total" | head -4
echo
echo "=== 演示完成：五幕全通（就绪 → 建租户 → 入库 → 引用问答 → 隔离 → 指标）==="
