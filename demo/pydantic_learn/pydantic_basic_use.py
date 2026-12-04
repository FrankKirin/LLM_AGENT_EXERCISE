from pydantic import BaseModel

class SessionState(BaseModel):
    session_id: str
    user_id: str

if __name__ == "__main__":
    session = SessionState(session_id="SID1234", user_id="UID1234")

    print("SessionState类展示pydantic的model_dump_json()")
    print(f"model_dump_json方法: {session.model_dump_json()}, 类型:{type(session.model_dump_json())}")