# ADR-004 请求中间件

- **状态**：已采纳
- **日期**：2026-12

## 背景
各个router在处理请求的时候从HTTP请求报文过来的tenant_id信息获取后放到下游业务代码中

## 考虑过的方案
- A：各个router各自解析：重复工作，各个router自己写一遍解析逻辑, 一旦楼盖就很麻烦：租户A的Key能检索到租户B的文档
- B：FastAPI依赖注入 Depends()，Depends只在路由层生效
- C: 存在request.state里，下游取
- D: 中间件 + contextvars

## 决策
中间件+contextvars:

## 理由
- 不穿透签名
- 任意深度可取
- 异步隔离由contextvars自身保证
- 无需request对象

## 后果
