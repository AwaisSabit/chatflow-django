(function () {
  var panel = document.getElementById("chat-panel");
  if (!panel) return;
  var username = panel.dataset.username;
  var box = document.getElementById("messages");
  var form = document.getElementById("chat-form");
  var input = document.getElementById("chat-input");
  var typingEl = document.getElementById("typing");
  var statusEl = document.getElementById("chat-status");
  var scheme = window.location.protocol === "https:" ? "wss://" : "ws://";
  var socket = null;
  var reconnectDelay = 1000;
  var typingTimer = null;
  var typingSent = false;

  function scrollDown() { box.scrollTop = box.scrollHeight; }
  scrollDown();

  function connect() {
    socket = new WebSocket(scheme + window.location.host + panel.dataset.wsPath);
    socket.onopen = function () {
      reconnectDelay = 1000;
      statusEl.textContent = "Connected — messages are live.";
    };
    socket.onclose = function () {
      statusEl.textContent = "Disconnected. Reconnecting…";
      setTimeout(connect, reconnectDelay);
      reconnectDelay = Math.min(reconnectDelay * 2, 15000);
    };
    socket.onmessage = handleMessage;
  }

  function handleMessage(event) {
    var data = JSON.parse(event.data);
    if (data.type === "message") {
      var note = document.getElementById("empty-note");
      if (note) note.remove();
      var div = document.createElement("div");
      div.className = "msg" + (data.sender === username ? " mine" : "");
      var sender = document.createElement("span");
      sender.className = "sender";
      sender.textContent = data.sender;
      var body = document.createElement("span");
      body.className = "body";
      body.textContent = data.body;
      var time = document.createElement("span");
      time.className = "time";
      time.textContent = new Date(data.created_at).toLocaleString();
      div.append(sender, body, time);
      box.appendChild(div);
      typingEl.textContent = "";
      scrollDown();
    } else if (data.type === "typing") {
      typingEl.textContent = data.is_typing ? data.sender + " is typing…" : "";
    } else if (data.type === "error") {
      statusEl.textContent = data.error;
    }
  };

  function sendTyping(isTyping) {
    if (socket && socket.readyState === WebSocket.OPEN) {
      socket.send(JSON.stringify({ type: "typing", is_typing: isTyping }));
    }
  }

  input.addEventListener("input", function () {
    if (!typingSent) { sendTyping(true); typingSent = true; }
    clearTimeout(typingTimer);
    typingTimer = setTimeout(function () { sendTyping(false); typingSent = false; }, 1500);
  });

  form.addEventListener("submit", function (event) {
    event.preventDefault();
    var body = input.value.trim();
    if (!body || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({ type: "message", body: body }));
    input.value = "";
    sendTyping(false);
    typingSent = false;
  });
  connect();
})();
