from fastapi import FastAPI, APIRouter, HTTPException
from dotenv import load_dotenv
from starlette.middleware.cors import CORSMiddleware
from motor.motor_asyncio import AsyncIOMotorClient
import os
import logging
from pathlib import Path
from pydantic import BaseModel, Field, ConfigDict
from typing import List, Optional
import uuid
from datetime import datetime, timezone
from emergentintegrations.llm.chat import LlmChat, UserMessage

ROOT_DIR = Path(__file__).parent
load_dotenv(ROOT_DIR / '.env')

# MongoDB connection
mongo_url = os.environ['MONGO_URL']
client = AsyncIOMotorClient(mongo_url)
db = client[os.environ['DB_NAME']]

# Create the main app without a prefix
app = FastAPI()

# Create a router with the /api prefix
api_router = APIRouter(prefix="/api")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


# Define Models
class ChatMessage(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    session_id: str
    role: str  # 'user' or 'assistant'
    content: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    message: str
    session_id: str
    timestamp: datetime

class ConversationHistory(BaseModel):
    session_id: str
    messages: List[ChatMessage]


# Add your routes to the router instead of directly to app
@api_router.get("/")
async def root():
    return {"message": "مرحباً بك في تطبيق الذكاء الاصطناعي", "status": "active"}


@api_router.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    try:
        # Generate session ID if not provided
        session_id = request.session_id or str(uuid.uuid4())
        
        # Get EMERGENT_LLM_KEY from environment
        api_key = os.environ.get('EMERGENT_LLM_KEY')
        if not api_key:
            raise HTTPException(status_code=500, detail="API key not configured")
        
        # Save user message to database
        user_msg = ChatMessage(
            session_id=session_id,
            role="user",
            content=request.message
        )
        user_doc = user_msg.model_dump()
        user_doc['timestamp'] = user_doc['timestamp'].isoformat()
        await db.chat_messages.insert_one(user_doc)
        
        # Initialize LLM chat with Claude Sonnet 4 (أقوى نموذج)
        chat = LlmChat(
            api_key=api_key,
            session_id=session_id,
            system_message="أنت مساعد ذكي ومفيد متخصص في اللغة العربية. تجيب بطريقة احترافية وودودة. قدم إجابات دقيقة ومفصلة. عند كتابة الكود البرمجي، استخدم markdown code blocks مع تحديد اللغة مثل: ```python أو ```javascript"
        ).with_model("anthropic", "claude-4-sonnet-20250514")
        
        # Create user message
        user_message = UserMessage(text=request.message)
        
        # Get response from AI
        ai_response = await chat.send_message(user_message)
        
        # Save AI response to database
        ai_msg = ChatMessage(
            session_id=session_id,
            role="assistant",
            content=ai_response
        )
        ai_doc = ai_msg.model_dump()
        ai_doc['timestamp'] = ai_doc['timestamp'].isoformat()
        await db.chat_messages.insert_one(ai_doc)
        
        return ChatResponse(
            message=ai_response,
            session_id=session_id,
            timestamp=ai_msg.timestamp
        )
        
    except Exception as e:
        logger.error(f"Error in chat endpoint: {str(e)}")
        raise HTTPException(status_code=500, detail=f"خطأ في معالجة الرسالة: {str(e)}")


@api_router.get("/conversations/{session_id}", response_model=ConversationHistory)
async def get_conversation(session_id: str):
    try:
        # Get all messages for this session
        messages_cursor = db.chat_messages.find(
            {"session_id": session_id}, 
            {"_id": 0}
        ).sort("timestamp", 1)
        
        messages = await messages_cursor.to_list(1000)
        
        # Convert ISO string timestamps back to datetime objects
        for msg in messages:
            if isinstance(msg['timestamp'], str):
                msg['timestamp'] = datetime.fromisoformat(msg['timestamp'])
        
        return ConversationHistory(
            session_id=session_id,
            messages=[ChatMessage(**msg) for msg in messages]
        )
        
    except Exception as e:
        logger.error(f"Error getting conversation: {str(e)}")
        raise HTTPException(status_code=500, detail="خطأ في جلب المحادثة")


@api_router.get("/sessions")
async def get_sessions():
    try:
        # Get all unique session IDs
        sessions = await db.chat_messages.distinct("session_id")
        
        # Get the last message for each session
        session_info = []
        for session_id in sessions:
            last_msg = await db.chat_messages.find_one(
                {"session_id": session_id},
                {"_id": 0},
                sort=[("timestamp", -1)]
            )
            if last_msg:
                if isinstance(last_msg['timestamp'], str):
                    last_msg['timestamp'] = datetime.fromisoformat(last_msg['timestamp'])
                session_info.append({
                    "session_id": session_id,
                    "last_message": last_msg['content'][:50] + "..." if len(last_msg['content']) > 50 else last_msg['content'],
                    "last_updated": last_msg['timestamp'].isoformat()
                })
        
        # Sort by last updated
        session_info.sort(key=lambda x: x['last_updated'], reverse=True)
        
        return {"sessions": session_info}
        
    except Exception as e:
        logger.error(f"Error getting sessions: {str(e)}")
        raise HTTPException(status_code=500, detail="خطأ في جلب الجلسات")


@api_router.delete("/sessions/{session_id}")
async def delete_session(session_id: str):
    try:
        result = await db.chat_messages.delete_many({"session_id": session_id})
        return {"deleted": result.deleted_count, "session_id": session_id}
        
    except Exception as e:
        logger.error(f"Error deleting session: {str(e)}")
        raise HTTPException(status_code=500, detail="خطأ في حذف الجلسة")


# Include the router in the main app
app.include_router(api_router)

app.add_middleware(
    CORSMiddleware,
    allow_credentials=True,
    allow_origins=os.environ.get('CORS_ORIGINS', '*').split(','),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("shutdown")
async def shutdown_db_client():
    client.close()