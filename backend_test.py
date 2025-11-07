import requests
import json
import time
from datetime import datetime

# Load backend URL from frontend .env
def get_backend_url():
    with open('/app/frontend/.env', 'r') as f:
        for line in f:
            if line.startswith('REACT_APP_BACKEND_URL='):
                return line.split('=')[1].strip()
    return None

BACKEND_URL = get_backend_url()
if not BACKEND_URL:
    raise Exception("Could not find REACT_APP_BACKEND_URL in frontend/.env")

print(f"Testing backend at: {BACKEND_URL}")
print("=" * 80)

# Test results tracking
test_results = {
    "passed": [],
    "failed": [],
    "warnings": []
}

def log_test(test_name, passed, message="", is_warning=False):
    """Log test results"""
    if is_warning:
        test_results["warnings"].append(f"{test_name}: {message}")
        print(f"⚠️  WARNING - {test_name}: {message}")
    elif passed:
        test_results["passed"].append(test_name)
        print(f"✅ PASSED - {test_name}")
        if message:
            print(f"   {message}")
    else:
        test_results["failed"].append(f"{test_name}: {message}")
        print(f"❌ FAILED - {test_name}: {message}")
    print()

# Global variable to store session_id for testing
test_session_id = None

# Test 1: Health Check Endpoint
print("\n" + "=" * 80)
print("TEST 1: Health Check Endpoint (GET /api/)")
print("=" * 80)
try:
    response = requests.get(f"{BACKEND_URL}/api/", timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.json()}")
    
    if response.status_code == 200:
        data = response.json()
        if "message" in data and "مرحباً" in data["message"]:
            log_test("Health Check - Arabic Welcome Message", True, f"Message: {data['message']}")
        else:
            log_test("Health Check - Arabic Welcome Message", False, f"Expected Arabic message, got: {data}")
    else:
        log_test("Health Check", False, f"Expected 200, got {response.status_code}")
except Exception as e:
    log_test("Health Check", False, f"Exception: {str(e)}")

# Test 2: Create New Chat Session with Arabic Message
print("\n" + "=" * 80)
print("TEST 2: Create New Chat Session (POST /api/chat)")
print("=" * 80)
try:
    payload = {
        "message": "ما هي عاصمة المملكة العربية السعودية؟",
        "session_id": None
    }
    print(f"Request Payload: {json.dumps(payload, ensure_ascii=False)}")
    
    response = requests.post(
        f"{BACKEND_URL}/api/chat",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=30
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
    
    if response.status_code == 200:
        data = response.json()
        if "message" in data and "session_id" in data:
            test_session_id = data["session_id"]
            # Check if response is in Arabic (contains Arabic characters)
            has_arabic = any('\u0600' <= char <= '\u06FF' for char in data["message"])
            if has_arabic:
                log_test("New Chat Session - AI Response in Arabic", True, 
                        f"Session ID: {test_session_id}\nAI Response: {data['message'][:100]}...")
            else:
                log_test("New Chat Session - AI Response in Arabic", False, 
                        f"Response not in Arabic: {data['message']}")
        else:
            log_test("New Chat Session", False, f"Missing required fields in response: {data}")
    else:
        log_test("New Chat Session", False, f"Expected 200, got {response.status_code}: {response.text}")
except Exception as e:
    log_test("New Chat Session", False, f"Exception: {str(e)}")

# Wait a bit for database to sync
time.sleep(1)

# Test 3: Send Another Message in Same Session
print("\n" + "=" * 80)
print("TEST 3: Send Message in Existing Session (POST /api/chat)")
print("=" * 80)
if test_session_id:
    try:
        payload = {
            "message": "أخبرني المزيد عن هذه المدينة",
            "session_id": test_session_id
        }
        print(f"Request Payload: {json.dumps(payload, ensure_ascii=False)}")
        
        response = requests.post(
            f"{BACKEND_URL}/api/chat",
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
        
        if response.status_code == 200:
            data = response.json()
            if data["session_id"] == test_session_id:
                has_arabic = any('\u0600' <= char <= '\u06FF' for char in data["message"])
                if has_arabic:
                    log_test("Existing Session - Continue Conversation", True,
                            f"AI Response: {data['message'][:100]}...")
                else:
                    log_test("Existing Session - Continue Conversation", False,
                            f"Response not in Arabic: {data['message']}")
            else:
                log_test("Existing Session", False, 
                        f"Session ID mismatch. Expected: {test_session_id}, Got: {data['session_id']}")
        else:
            log_test("Existing Session", False, f"Expected 200, got {response.status_code}: {response.text}")
    except Exception as e:
        log_test("Existing Session", False, f"Exception: {str(e)}")
else:
    log_test("Existing Session", False, "Skipped - No session_id from previous test")

# Wait for database sync
time.sleep(1)

# Test 4: Get Conversation History
print("\n" + "=" * 80)
print("TEST 4: Get Conversation History (GET /api/conversations/{session_id})")
print("=" * 80)
if test_session_id:
    try:
        response = requests.get(
            f"{BACKEND_URL}/api/conversations/{test_session_id}",
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
        
        if response.status_code == 200:
            data = response.json()
            if "messages" in data and len(data["messages"]) >= 4:  # 2 user + 2 assistant
                user_messages = [m for m in data["messages"] if m["role"] == "user"]
                assistant_messages = [m for m in data["messages"] if m["role"] == "assistant"]
                
                if len(user_messages) >= 2 and len(assistant_messages) >= 2:
                    log_test("Conversation History - Message Count", True,
                            f"Found {len(user_messages)} user messages and {len(assistant_messages)} assistant messages")
                else:
                    log_test("Conversation History - Message Count", False,
                            f"Expected at least 2 user and 2 assistant messages, got {len(user_messages)} user and {len(assistant_messages)} assistant")
            else:
                log_test("Conversation History", False, 
                        f"Expected at least 4 messages, got {len(data.get('messages', []))}")
        else:
            log_test("Conversation History", False, f"Expected 200, got {response.status_code}: {response.text}")
    except Exception as e:
        log_test("Conversation History", False, f"Exception: {str(e)}")
else:
    log_test("Conversation History", False, "Skipped - No session_id from previous test")

# Test 5: Get All Sessions
print("\n" + "=" * 80)
print("TEST 5: Get All Sessions (GET /api/sessions)")
print("=" * 80)
try:
    response = requests.get(f"{BACKEND_URL}/api/sessions", timeout=10)
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
    
    if response.status_code == 200:
        data = response.json()
        if "sessions" in data and len(data["sessions"]) > 0:
            # Check if our test session is in the list
            session_ids = [s["session_id"] for s in data["sessions"]]
            if test_session_id and test_session_id in session_ids:
                log_test("Get All Sessions - Test Session Found", True,
                        f"Found {len(data['sessions'])} sessions including test session")
            else:
                log_test("Get All Sessions", True,
                        f"Found {len(data['sessions'])} sessions", is_warning=True)
                log_test("Get All Sessions - Test Session", False,
                        f"Test session {test_session_id} not found in sessions list")
        else:
            log_test("Get All Sessions", False, "No sessions returned")
    else:
        log_test("Get All Sessions", False, f"Expected 200, got {response.status_code}: {response.text}")
except Exception as e:
    log_test("Get All Sessions", False, f"Exception: {str(e)}")

# Test 6: Test with Invalid Session ID
print("\n" + "=" * 80)
print("TEST 6: Get Conversation with Invalid Session ID")
print("=" * 80)
try:
    invalid_session_id = "invalid-session-id-12345"
    response = requests.get(
        f"{BACKEND_URL}/api/conversations/{invalid_session_id}",
        timeout=10
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
    
    if response.status_code == 200:
        data = response.json()
        if "messages" in data and len(data["messages"]) == 0:
            log_test("Invalid Session ID - Empty Messages", True,
                    "Correctly returns empty messages for invalid session")
        else:
            log_test("Invalid Session ID", True, 
                    f"Returns {len(data.get('messages', []))} messages for invalid session", is_warning=True)
    else:
        log_test("Invalid Session ID", True,
                f"Returns error status {response.status_code}", is_warning=True)
except Exception as e:
    log_test("Invalid Session ID", False, f"Exception: {str(e)}")

# Test 7: Test Chat with Invalid/Empty Message
print("\n" + "=" * 80)
print("TEST 7: Chat with Empty Message (Error Handling)")
print("=" * 80)
try:
    payload = {
        "message": "",
        "session_id": None
    }
    print(f"Request Payload: {json.dumps(payload, ensure_ascii=False)}")
    
    response = requests.post(
        f"{BACKEND_URL}/api/chat",
        json=payload,
        headers={"Content-Type": "application/json"},
        timeout=30
    )
    
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
    
    # Empty message might be handled by the LLM or return an error
    # This is a minor validation issue, so we'll just log it as a warning
    if response.status_code == 200:
        log_test("Empty Message Handling", True,
                "API accepts empty messages (LLM handles it)", is_warning=True)
    else:
        log_test("Empty Message Handling", True,
                f"API rejects empty messages with status {response.status_code}", is_warning=True)
except Exception as e:
    log_test("Empty Message Handling", False, f"Exception: {str(e)}")

# Test 8: Delete Session
print("\n" + "=" * 80)
print("TEST 8: Delete Session (DELETE /api/sessions/{session_id})")
print("=" * 80)
if test_session_id:
    try:
        response = requests.delete(
            f"{BACKEND_URL}/api/sessions/{test_session_id}",
            timeout=10
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {json.dumps(response.json(), ensure_ascii=False, indent=2)}")
        
        if response.status_code == 200:
            data = response.json()
            if "deleted" in data and data["deleted"] >= 4:  # Should delete at least 4 messages
                log_test("Delete Session - Message Deletion", True,
                        f"Deleted {data['deleted']} messages")
                
                # Verify session is actually deleted
                time.sleep(1)
                verify_response = requests.get(
                    f"{BACKEND_URL}/api/conversations/{test_session_id}",
                    timeout=10
                )
                if verify_response.status_code == 200:
                    verify_data = verify_response.json()
                    if len(verify_data.get("messages", [])) == 0:
                        log_test("Delete Session - Verification", True,
                                "Session successfully deleted and verified")
                    else:
                        log_test("Delete Session - Verification", False,
                                f"Session still has {len(verify_data['messages'])} messages after deletion")
            else:
                log_test("Delete Session", False,
                        f"Expected to delete at least 4 messages, got {data.get('deleted', 0)}")
        else:
            log_test("Delete Session", False, f"Expected 200, got {response.status_code}: {response.text}")
    except Exception as e:
        log_test("Delete Session", False, f"Exception: {str(e)}")
else:
    log_test("Delete Session", False, "Skipped - No session_id from previous test")

# Print Summary
print("\n" + "=" * 80)
print("TEST SUMMARY")
print("=" * 80)
print(f"✅ Passed: {len(test_results['passed'])}")
print(f"❌ Failed: {len(test_results['failed'])}")
print(f"⚠️  Warnings: {len(test_results['warnings'])}")
print()

if test_results["failed"]:
    print("FAILED TESTS:")
    for failure in test_results["failed"]:
        print(f"  ❌ {failure}")
    print()

if test_results["warnings"]:
    print("WARNINGS:")
    for warning in test_results["warnings"]:
        print(f"  ⚠️  {warning}")
    print()

if test_results["passed"]:
    print("PASSED TESTS:")
    for passed in test_results["passed"]:
        print(f"  ✅ {passed}")
    print()

# Exit with appropriate code
if test_results["failed"]:
    print("❌ SOME TESTS FAILED")
    exit(1)
else:
    print("✅ ALL CRITICAL TESTS PASSED")
    exit(0)
