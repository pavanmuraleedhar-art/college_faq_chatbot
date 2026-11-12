const chatMessages = document.getElementById('chatMessages');
const chatForm = document.getElementById('chatForm');
const userInput = document.getElementById('userInput');
const sendButton = document.getElementById('sendButton');

function appendMessage(role, text) {
  const row = document.createElement('div');
  row.className = `message-row ${role}`;

  const bubble = document.createElement('div');
  bubble.className = 'message-bubble';
  bubble.textContent = text;

  row.appendChild(bubble);
  chatMessages.appendChild(row);
  chatMessages.scrollTop = chatMessages.scrollHeight;
}

function setLoadingState(isLoading) {
  sendButton.disabled = isLoading;
  sendButton.textContent = isLoading ? 'Sending...' : 'Send';
  userInput.disabled = isLoading;
}

async function loadHistory() {
  try {
    const response = await fetch('/api/history');
    if (!response.ok) {
      throw new Error('Unable to load chat history');
    }

    const data = await response.json();
    const history = data.history || [];

    history.forEach((item) => {
      appendMessage('user', item.user_message);
      appendMessage('bot', item.ai_response);
    });
  } catch (error) {
    console.error(error);
    appendMessage('bot', 'Unable to load saved chat history right now.');
  }
}

async function submitMessage(event) {
  event.preventDefault();

  const message = userInput.value.trim();
  if (!message) {
    return;
  }

  appendMessage('user', message);
  userInput.value = '';
  setLoadingState(true);

  try {
    const response = await fetch('/api/chat', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ message }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(data.error || 'Request failed');
    }

    appendMessage('bot', data.response || 'No response received.');
  } catch (error) {
    appendMessage('bot', error.message || 'Something went wrong. Please try again.');
  } finally {
    setLoadingState(false);
    userInput.focus();
  }
}

chatForm.addEventListener('submit', submitMessage);
loadHistory();
