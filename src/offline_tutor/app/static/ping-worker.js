// Heartbeat for the local server. Runs in a worker so it keeps going while
// the window is in the background. Tells the page "down" if the server is gone.
"use strict";

var timer = null;
var failures = 0;

function ping() {
  fetch("/api/ping", { cache: "no-store" }).then(function (response) {
    failures = response.ok ? 0 : failures + 1;
  }).catch(function () {
    failures += 1;
  }).then(function () {
    if (failures >= 2) {
      clearInterval(timer);
      postMessage("down");
    }
  });
}

onmessage = function (event) {
  if (timer !== null) { clearInterval(timer); }
  timer = setInterval(ping, event.data.intervalMs);
  ping();
};
