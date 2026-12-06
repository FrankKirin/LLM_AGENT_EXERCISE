import asyncio

# 创建锁
look = asyncio.Lock()

# 获取锁
await look.acquire()

# 使用async with能够自动完成锁的获取和释放
async with asyncio.Lock():
    pass
