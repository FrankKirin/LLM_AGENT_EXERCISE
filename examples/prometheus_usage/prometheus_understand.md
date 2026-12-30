## 理解Prometheus
### 为什么要用Prometheus

### Metric Type（指标类型）
- Counter: 只增不减; 累计处理多少次Agent请求； 累计发生多少次LLM调用失败； 累计出发多少次人工转接？
- Gauge: 可以增加和减少
- Histogram: 直方图[AI Agent项目重点掌握]
- Summary: 摘要，统计观测值的数量和综合，能够计算分位数, 初级工程师暂时不需要重点掌握

### 指标
P95: 100次请求中95%请求耗时不超过的那个时间值