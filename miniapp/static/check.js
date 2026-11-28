const status = document.getElementById("status");
const tg = window.Telegram && window.Telegram.WebApp;

async function check() {
  if (!tg || !tg.initData) {
    status.textContent = "Open this page from the Telegram bot to sign in.";
    status.className = "bad";
    return;
  }
  tg.ready();
  const response = await fetch("/api/me", { headers: { Authorization: "tma " + tg.initData } });
  const body = await response.json();
  if (response.ok) {
    status.textContent = "Signed in as " + body.display_name + (body.can_submit ? "" : " (listing is limited to demo users)");
    status.className = "ok";
  } else {
    status.textContent = body.error.message.en;
    status.className = "bad";
  }
}

check().catch(() => {
  status.textContent = "Could not reach the server.";
  status.className = "bad";
});
