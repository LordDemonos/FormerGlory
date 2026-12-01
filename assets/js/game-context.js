(function () {
  var games = {
    quarm: { name: "Project Quarm", home: "/aboutme" },
    wow: { name: "WoW Forever", home: "/wow/" },
    mm: { name: "Monsters & Memories", home: "/mm/" },
    adrullan: { name: "Adrullan", home: "/adrullan/" }
  };

  var game = document.body.getAttribute("data-game");

  if (game && games[game]) {
    try {
      localStorage.setItem("fg-game", game);
    } catch (error) {
      return;
    }
  }

  var slot = document.getElementById("continue-game");
  if (!slot || game !== "portal") {
    return;
  }

  var saved;
  try {
    saved = localStorage.getItem("fg-game");
  } catch (error) {
    return;
  }

  var info = games[saved];
  if (!info) {
    return;
  }

  var link = document.createElement("a");
  link.href = info.home;
  link.textContent = "Continue to " + info.name;
  slot.appendChild(link);
  slot.hidden = false;
})();
