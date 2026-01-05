// API Configuration
const API_BASE_URL = window.location.origin;
const WS_URL = API_BASE_URL.replace('http://', 'ws://').replace('https://', 'wss://');

// DOM Elements
const chatMessages = document.getElementById('chatMessages');
const messageInput = document.getElementById('messageInput');
const sendButton = document.getElementById('sendButton');
const micButton = document.getElementById('micButton');
const fileInput = document.getElementById('fileInput');
const uploadButton = document.getElementById('uploadButton');
const uploadStatus = document.getElementById('uploadStatus');
const connectionStatus = document.getElementById('connectionStatus');

// UI Elements
const chatToggleButton = document.getElementById('chatToggleButton');
const chatPopup = document.getElementById('chatPopup');
const closeChatButton = document.getElementById('closeChatButton');
const navItems = document.querySelectorAll('.nav-item');
const pageTitle = document.getElementById('pageTitle');
const pageContent = document.getElementById('pageContent');

// State
let sessionId = null;
let isProcessing = false;
let isRecording = false;
let recognition = null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    // Chat UI Events
    chatToggleButton.addEventListener('click', toggleChat);
    closeChatButton.addEventListener('click', toggleChat);
    
    // Message Events
    messageInput.addEventListener('keypress', handleKeyPress);
    sendButton.addEventListener('click', handleSendMessage);
    
    // File upload handlers
    if (uploadButton) {
        uploadButton.addEventListener('click', () => fileInput.click());
        fileInput.addEventListener('change', handleFileUpload);
    }
    
    // Sidebar Navigation
    navItems.forEach(item => {
        item.addEventListener('click', (e) => {
            e.preventDefault();
            const page = item.getAttribute('data-page');
            navigateTo(page);
        });
    });

    // Initialize Speech Recognition
    initSpeechRecognition();
    micButton.addEventListener('click', toggleSpeechRecognition);
    
    // Load initial page
    const initialPage = window.location.hash.substring(1) || 'dashboard';
    navigateTo(initialPage);
});

// Navigation logic
function navigateTo(page) {
    // Update Active State
    navItems.forEach(item => {
        if (item.getAttribute('data-page') === page) {
            item.classList.add('active');
        } else {
            item.classList.remove('active');
        }
    });

    // Update Title and Hash
    pageTitle.textContent = page.charAt(0).toUpperCase() + page.slice(1);
    window.location.hash = page;

    // Load Dummy Content
    renderPage(page);
}

function renderPage(page) {
    let content = `<div class="dummy-card"><h3>${page}</h3><p>This is a placeholder for the ${page} page.</p></div>`;
    pageContent.innerHTML = content;
}

// Chat UI logic
function toggleChat() {
    chatPopup.classList.toggle('hidden');
    if (!chatPopup.classList.contains('hidden')) {
        messageInput.focus();
    }
}

// Handle file upload
async function handleFileUpload(e) {
    const file = e.target.files[0];
    if (!file) return;

    const formData = new FormData();
    formData.append('file', file);

    uploadStatus.textContent = `Uploading ${file.name}...`;
    uploadStatus.className = 'upload-status';
    uploadButton.disabled = true;

    try {
        const response = await fetch(`${API_BASE_URL}/api/ai-agent/upload`, {
            method: 'POST',
            body: formData
        });

        const data = await response.json();
        
        if (response.ok) {
            uploadStatus.textContent = `✓ ${file.name} ingested!`;
            uploadStatus.className = 'upload-status success';
            addMessage(`I've processed the file "${file.name}". You can now ask me questions about its content!`, 'bot');
        } else {
            throw new Error(data.detail || 'Upload failed');
        }
    } catch (error) {
        console.error('Upload error:', error);
        uploadStatus.textContent = `✗ Error: ${error.message}`;
        uploadStatus.className = 'upload-status error';
    } finally {
        uploadButton.disabled = false;
        fileInput.value = ''; // Reset for same file re-upload
    }
}

// Initialize Speech Recognition
function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    
    if (SpeechRecognition) {
        recognition = new SpeechRecognition();
        recognition.continuous = true;
        recognition.interimResults = true;
        recognition.lang = 'en-US';

        recognition.onstart = () => {
            isRecording = true;
            micButton.classList.add('recording');
            updateConnectionStatus('recording', 'Listening...');
        };

        recognition.onresult = (event) => {
            let interimTranscript = '';
            let finalTranscript = '';

            for (let i = event.resultIndex; i < event.results.length; ++i) {
                if (event.results[i].isFinal) {
                    finalTranscript += event.results[i][0].transcript;
                } else {
                    interimTranscript += event.results[i][0].transcript;
                }
            }

            // Put the text in the input box
            if (finalTranscript) {
                messageInput.value = finalTranscript;
            } else if (interimTranscript) {
                messageInput.value = interimTranscript;
            }
        };

        recognition.onerror = (event) => {
            console.error('Speech recognition error:', event.error);
            stopSpeechRecognition();
            if (event.error === 'not-allowed') {
                addMessage('Microphone access denied. Please check your browser permissions.', 'bot', null, true);
            }
        };

        recognition.onend = () => {
            stopSpeechRecognition();
        };
    } else {
        console.warn('Speech recognition not supported in this browser');
        micButton.style.display = 'none';
    }
}

function toggleSpeechRecognition() {
    if (isRecording) {
        stopSpeechRecognition();
    } else {
        startSpeechRecognition();
    }
}

function startSpeechRecognition() {
    if (recognition && !isRecording) {
        messageInput.value = '';
        recognition.start();
    }
}

function stopSpeechRecognition() {
    if (recognition && isRecording) {
        recognition.stop();
        isRecording = false;
        micButton.classList.remove('recording');
        updateConnectionStatus('connected', 'Ready');
    }
}

// Handle Enter key
function handleKeyPress(e) {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        handleSendMessage();
    }
}

// Handle send message
async function handleSendMessage() {
    const message = messageInput.value.trim();
    
    if (!message || isProcessing) {
        return;
    }
    
    // Add user message to chat
    addMessage(message, 'user');
    messageInput.value = '';
    
    // Show loading
    const loadingId = addLoadingMessage();
    isProcessing = true;
    sendButton.disabled = true;
    
    try {
        // Send query to API
        const response = await fetch(`${API_BASE_URL}/api/ai-agent/query`, {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                message: message,
                session_id: sessionId,
                context: {
                    current_page: window.location.hash || '#dashboard'
                }
            })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Update session ID
        if (data.session_id) {
            sessionId = data.session_id;
        }
        
        // Remove loading and add bot response
        removeLoadingMessage(loadingId);
        addMessage(data.content, 'bot', data.tool_used);

        // Handle Navigation
        if (data.target_route) {
            const page = data.target_route.replace('#', '');
            setTimeout(() => {
                navigateTo(page);
            }, 1000); // Small delay so user can read the confirmation
        }
        
    } catch (error) {
        console.error('Error:', error);
        removeLoadingMessage(loadingId);
        addMessage(
            'Sorry, I encountered an error processing your request. Please try again.',
            'bot',
            null,
            true
        );
    } finally {
        isProcessing = false;
        sendButton.disabled = false;
        messageInput.focus();
    }
}

// Add message to chat
function addMessage(text, type, toolUsed = null, isError = false) {
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${type}-message`;
    
    const contentDiv = document.createElement('div');
    contentDiv.className = `message-content ${isError ? 'error-message' : ''}`;
    
    // Format text (preserve line breaks)
    const formattedText = formatMessage(text);
    contentDiv.innerHTML = formattedText;
    
    // Add tool badge if available
    if (toolUsed && !isError) {
        const toolBadge = document.createElement('div');
        toolBadge.className = 'tool-badge';
        toolBadge.textContent = `Using: ${toolUsed}`;
        contentDiv.appendChild(toolBadge);
    }
    
    messageDiv.appendChild(contentDiv);
    chatMessages.appendChild(messageDiv);
    
    // Scroll to bottom
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return messageDiv;
}

// Format message text
function formatMessage(text) {
    // Convert line breaks to <br>
    let formatted = text.replace(/\n/g, '<br>');
    
    // Convert markdown-style bold (**text**)
    formatted = formatted.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Convert markdown-style italic (*text*)
    formatted = formatted.replace(/(?<!\*)\*(?!\*)(.*?)(?<!\*)\*(?!\*)/g, '<em>$1</em>');
    
    return formatted;
}

// Add loading message
function addLoadingMessage() {
    const loadingDiv = document.createElement('div');
    loadingDiv.className = 'message bot-message';
    loadingDiv.id = `loading-${Date.now()}`;
    
    const loadingContent = document.createElement('div');
    loadingContent.className = 'loading';
    
    const dots = document.createElement('div');
    dots.className = 'loading-dots';
    dots.innerHTML = '<div class="loading-dot"></div><div class="loading-dot"></div><div class="loading-dot"></div>';
    
    loadingContent.appendChild(document.createTextNode('Thinking'));
    loadingContent.appendChild(dots);
    loadingDiv.appendChild(loadingContent);
    
    chatMessages.appendChild(loadingDiv);
    chatMessages.scrollTop = chatMessages.scrollHeight;
    
    return loadingDiv.id;
}

// Remove loading message
function removeLoadingMessage(loadingId) {
    const loadingElement = document.getElementById(loadingId);
    if (loadingElement) {
        loadingElement.remove();
    }
}

// Update connection status (for WebSocket if needed in future)
function updateConnectionStatus(status, text) {
    const statusDot = connectionStatus.querySelector('.status-dot');
    const statusText = connectionStatus.querySelector('span:last-child');
    
    if (status === 'connected') {
        statusDot.style.background = '#4caf50';
    } else if (status === 'disconnected') {
        statusDot.style.background = '#f44336';
    } else {
        statusDot.style.background = '#ff9800';
    }
    
    if (statusText) {
        statusText.textContent = text || 'Ready';
    }
}

