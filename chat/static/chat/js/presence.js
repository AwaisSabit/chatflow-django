(function () {
  var scheme = window.location.protocol === "https:" ? "wss://" : "ws://";
  function connect() {
    var socket = new WebSocket(scheme + window.location.host + "/ws/presence/");
    socket.onclose = function () { setTimeout(connect, 3000); };
    socket.onmessage = handleMessage;
  }
  function handleMessage(event) {
    var data = JSON.parse(event.data);
    if (data.type !== "presence") return;
    document.querySelectorAll('[data-presence-user="' + data.username + '"]').forEach(function (dot) {
      dot.classList.toggle("online", data.is_online);
    });
    document.querySelectorAll('[data-presence-label="' + data.username + '"]').forEach(function (label) {
      label.textContent = data.is_online ? "online" : "offline";
    });
  };
  connect();
})();
