# ADR-005 RAG参数

- **状态**：已采纳
- **日期**：2026-12

## 背景
针对文档有不同长短的语料，需要确定合适的RAG参数，chunk_size和over_lap_size
chunk_size决定检索单元的语义粒度，overlap决定跨块语义的连续性
chunk_size偏小会导致语义碎片化，偏大会导致检索精度下降
另外chunk_size不能超过embedding模型的最大输入长度，512/8192tokens
要处理的文本场景：
- 短回答条目：客服话术，one-liner SOP: 50-200字
- 中等主题文档：单篇术语说明，单篇HS编码要点
- 长法规文档：Incoterms 2020规则详解
- 表格文档(行语义)：运费附加费表，HS编码速查表，港口代码表
- 流程步骤文档（步骤语义）：改单流程、退运流程
- 双语术语表: 新手上手glossary, FOB船上交货
![alt text](image.png)


## 考虑过的方案


## 决策
chunk_size = 1200
overlap = 200

## 理由



## 后果
