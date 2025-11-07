import React, { useState, useEffect, useRef } from 'react';
import '@/App.css';
import axios from 'axios';
import { Send, Sparkles, MessageCircle, Trash2, Plus, Menu, X, Copy, Check } from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { vscDarkPlus } from 'react-syntax-highlighter/dist/esm/styles/prism';

const BACKEND_URL = process.env.REACT_APP_BACKEND_URL;
const API = `${BACKEND_URL}/api`;

function App() {
  const [messages, setMessages] = useState([]);
  const [inputMessage, setInputMessage] = useState('');
  const [sessionId, setSessionId] = useState(null);
  const [isLoading, setIsLoading] = useState(false);
  const [sessions, setSessions] = useState([]);
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [copiedCode, setCopiedCode] = useState('');
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages]);

  useEffect(() => {
    loadSessions();
  }, []);

  const loadSessions = async () => {
    try {
      const response = await axios.get(`${API}/sessions`);
      setSessions(response.data.sessions || []);
    } catch (error) {
      console.error('Error loading sessions:', error);
    }
  };

  const loadConversation = async (sid) => {
    try {
      const response = await axios.get(`${API}/conversations/${sid}`);
      setMessages(response.data.messages || []);
      setSessionId(sid);
      setSidebarOpen(false);
    } catch (error) {
      console.error('Error loading conversation:', error);
    }
  };

  const startNewChat = () => {
    setMessages([]);
    setSessionId(null);
    setSidebarOpen(false);
  };

  const deleteSession = async (sid) => {
    try {
      await axios.delete(`${API}/sessions/${sid}`);
      if (sessionId === sid) {
        startNewChat();
      }
      loadSessions();
    } catch (error) {
      console.error('Error deleting session:', error);
    }
  };

  const copyToClipboard = (text, codeId) => {
    navigator.clipboard.writeText(text);
    setCopiedCode(codeId);
    setTimeout(() => setCopiedCode(''), 2000);
  };

  const sendMessage = async (e) => {
    e.preventDefault();
    if (!inputMessage.trim() || isLoading) return;

    const userMessage = {
      role: 'user',
      content: inputMessage,
      timestamp: new Date().toISOString()
    };

    setMessages(prev => [...prev, userMessage]);
    setInputMessage('');
    setIsLoading(true);

    try {
      const response = await axios.post(`${API}/chat`, {
        message: inputMessage,
        session_id: sessionId
      });

      const aiMessage = {
        role: 'assistant',
        content: response.data.message,
        timestamp: response.data.timestamp
      };

      setMessages(prev => [...prev, aiMessage]);
      
      if (!sessionId) {
        setSessionId(response.data.session_id);
        loadSessions();
      }
    } catch (error) {
      console.error('Error sending message:', error);
      const errorMessage = {
        role: 'assistant',
        content: 'عذراً، حدث خطأ في إرسال الرسالة. يرجى المحاولة مرة أخرى.',
        timestamp: new Date().toISOString()
      };
      setMessages(prev => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const CodeBlock = ({ node, inline, className, children, ...props }) => {
    const match = /language-(\w+)/.exec(className || '');
    const codeString = String(children).replace(/\n$/, '');
    const codeId = `code-${Math.random()}`;
    
    return !inline && match ? (
      <div className="code-block-container">
        <div className="code-block-header">
          <div className="code-header-left">
            <div className="code-dots">
              <span className="dot dot-red"></span>
              <span className="dot dot-yellow"></span>
              <span className="dot dot-green"></span>
            </div>
            <span className="code-language">{match[1].toUpperCase()}</span>
          </div>
          <button
            className="copy-code-btn"
            onClick={() => copyToClipboard(codeString, codeId)}
          >
            {copiedCode === codeId ? (
              <><Check size={16} /> تم النسخ</>
            ) : (
              <><Copy size={16} /> نسخ</>
            )}
          </button>
        </div>
        <SyntaxHighlighter
          style={vscDarkPlus}
          language={match[1]}
          PreTag="div"
          showLineNumbers={true}
          wrapLines={true}
          lineNumberStyle={{
            minWidth: '3em',
            paddingRight: '1em',
            paddingLeft: '0.5em',
            color: '#6272a4',
            borderRight: '2px solid #44475a',
            marginRight: '1em',
            userSelect: 'none'
          }}
          {...props}
        >
          {codeString}
        </SyntaxHighlighter>
      </div>
    ) : (
      <code className={className} {...props}>
        {children}
      </code>
    );
  };

  return (
    <div className="app-container">
      {/* Sidebar */}
      <div className={`sidebar ${sidebarOpen ? 'sidebar-open' : ''}`}>
        <div className="sidebar-header">
          <div className="sidebar-title">
            <div className="sidebar-icon-wrapper">
              <Sparkles className="sidebar-icon" size={24} />
            </div>
            <h2>المحادثات</h2>
          </div>
          <button 
            className="sidebar-close-btn"
            onClick={() => setSidebarOpen(false)}
          >
            <X size={24} />
          </button>
        </div>
        
        <button className="new-chat-btn" onClick={startNewChat}>
          <Plus size={20} />
          <span>محادثة جديدة</span>
        </button>

        <div className="sessions-list">
          {sessions.map((session) => (
            <div key={session.session_id} className="session-item">
              <button
                className={`session-btn ${sessionId === session.session_id ? 'active' : ''}`}
                onClick={() => loadConversation(session.session_id)}
              >
                <MessageCircle size={18} />
                <span className="session-text">{session.last_message}</span>
              </button>
              <button
                className="delete-session-btn"
                onClick={(e) => {
                  e.stopPropagation();
                  deleteSession(session.session_id);
                }}
              >
                <Trash2 size={16} />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Main Chat Area */}
      <div className="main-content">
        {/* Header */}
        <div className="chat-header">
          <button 
            className="menu-btn"
            onClick={() => setSidebarOpen(!sidebarOpen)}
          >
            <Menu size={24} />
          </button>
          <div className="header-title">
            <div className="header-icon-wrapper">
              <Sparkles className="header-icon" size={28} />
            </div>
            <div>
              <h1>مساعد الذكاء الاصطناعي</h1>
              <p className="header-subtitle">مدعوم بـ Claude Sonnet 4</p>
            </div>
          </div>
        </div>

        {/* Messages Area */}
        <div className="messages-container">
          {messages.length === 0 ? (
            <div className="welcome-screen">
              <div className="welcome-icon">
                <Sparkles size={72} />
              </div>
              <h2 className="welcome-title">مرحباً بك في مساعد الذكاء الاصطناعي</h2>
              <p className="welcome-subtitle">اسأل أي سؤال وسأساعدك بإجابات دقيقة ومفيدة</p>
              <div className="example-prompts">
                <button 
                  className="example-btn"
                  onClick={() => setInputMessage('اكتب لي كود Python لحساب الأعداد الأولية')}
                >
                  💻 اكتب لي كود Python لحساب الأعداد الأولية
                </button>
                <button 
                  className="example-btn"
                  onClick={() => setInputMessage('اشرح لي الذكاء الاصطناعي بطريقة مبسطة')}
                >
                  🤖 اشرح لي الذكاء الاصطناعي بطريقة مبسطة
                </button>
                <button 
                  className="example-btn"
                  onClick={() => setInputMessage('ما هي أفضل طرق تعلم البرمجة؟')}
                >
                  📚 ما هي أفضل طرق تعلم البرمجة؟
                </button>
              </div>
            </div>
          ) : (
            <div className="messages-list">
              {messages.map((message, index) => (
                <div
                  key={index}
                  className={`message ${message.role === 'user' ? 'user-message' : 'ai-message'}`}
                >
                  <div className="message-avatar">
                    {message.role === 'user' ? '👤' : '🤖'}
                  </div>
                  <div className="message-content">
                    {message.role === 'user' ? (
                      <div className="message-text">{message.content}</div>
                    ) : (
                      <ReactMarkdown
                        components={{
                          code: CodeBlock
                        }}
                      >
                        {message.content}
                      </ReactMarkdown>
                    )}
                  </div>
                </div>
              ))}
              {isLoading && (
                <div className="message ai-message">
                  <div className="message-avatar">🤖</div>
                  <div className="message-content">
                    <div className="typing-indicator">
                      <span></span>
                      <span></span>
                      <span></span>
                    </div>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="input-container">
          <form onSubmit={sendMessage} className="input-form">
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="اكتب رسالتك هنا..."
              className="message-input"
              disabled={isLoading}
              dir="rtl"
            />
            <button
              type="submit"
              className="send-btn"
              disabled={isLoading || !inputMessage.trim()}
            >
              <Send size={20} />
            </button>
          </form>
        </div>
      </div>

      {/* Overlay */}
      {sidebarOpen && (
        <div 
          className="sidebar-overlay"
          onClick={() => setSidebarOpen(false)}
        />
      )}
    </div>
  );
}

export default App;
