/**
 * agroveda-auth.js
 * ─────────────────────────────────────────────────────────────
 * Drop this <script src="/agroveda-auth.js"></script> into any page.
 *
 * Options (set on window before including this script):
 *   window.AV_PROTECTED  = true   → redirect to /login if not logged in
 *   window.AV_ADMIN_ONLY = true   → redirect to /login if not admin
 *
 * What it does:
 *   1. Calls GET /api/auth-status to check session
 *   2. If protected + not logged in → redirect to /login?next=<current path>
 *   3. Injects a profile circle at top-right of every page
 *      - Shows first letter of user's name
 *      - Dropdown with name, role badge, logout
 */

(function () {
  const PROTECTED  = window.AV_PROTECTED  || false;
  const ADMIN_ONLY = window.AV_ADMIN_ONLY || false;

  // ── Inject CSS ────────────────────────────────────────────
  const style = document.createElement('style');
  style.textContent = `
    #av-profile-wrap {
      position: fixed;
      top: 12px;
      right: 18px;
      z-index: 9999;
      font-family: 'DM Sans', 'Nunito', sans-serif;
    }
    #av-circle {
      width: 40px; height: 40px;
      border-radius: 50%;
      background: linear-gradient(135deg,#1a3d0a,#4a8c22);
      color: white;
      font-size: 1rem; font-weight: 700;
      display: flex; align-items: center; justify-content: center;
      cursor: pointer;
      box-shadow: 0 2px 12px rgba(26,61,10,.35);
      border: 2.5px solid rgba(255,255,255,.85);
      transition: transform .2s, box-shadow .2s;
      user-select: none;
    }
    #av-circle:hover { transform: scale(1.07); box-shadow: 0 4px 18px rgba(26,61,10,.45); }
    #av-circle.admin-circle {
      background: linear-gradient(135deg,#1a237e,#3949ab);
    }
    #av-dropdown {
      display: none;
      position: absolute;
      top: 48px; right: 0;
      background: white;
      border-radius: 14px;
      box-shadow: 0 8px 32px rgba(0,0,0,.18);
      min-width: 200px;
      overflow: hidden;
      animation: avDrop .18s ease;
      border: 1px solid #e8f0e0;
    }
    #av-dropdown.open { display: block; }
    @keyframes avDrop { from{opacity:0;transform:translateY(-8px)} to{opacity:1;transform:translateY(0)} }
    .av-dd-head {
      padding: 14px 16px 10px;
      border-bottom: 1px solid #f0f5e8;
    }
    .av-dd-name {
      font-weight: 700; font-size: .92rem; color: #1a3d0a;
      white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
    }
    .av-dd-role {
      font-size: .72rem; font-weight: 700; margin-top: 4px;
      display: inline-block; padding: 2px 9px; border-radius: 20px;
    }
    .av-role-farmer { background: #dcfce7; color: #166534; }
    .av-role-admin  { background: #e8eaf6; color: #1a237e; }
    .av-dd-item {
      display: flex; align-items: center; gap: 10px;
      padding: 11px 16px; font-size: .87rem; color: #3d5c1a;
      cursor: pointer; text-decoration: none;
      transition: background .15s;
    }
    .av-dd-item:hover { background: #f0f7e6; }
    .av-dd-item.logout { color: #991b1b; }
    .av-dd-item.logout:hover { background: #fee2e2; }
    .av-dd-sep { height: 1px; background: #f0f5e8; margin: 4px 0; }
  `;
  document.head.appendChild(style);

  // ── Inject HTML ───────────────────────────────────────────
  const wrap = document.createElement('div');
  wrap.id = 'av-profile-wrap';
  wrap.innerHTML = `
    <div id="av-circle" title="Account"></div>
    <div id="av-dropdown">
      <div class="av-dd-head">
        <div class="av-dd-name" id="av-dd-name">—</div>
        <span class="av-dd-role" id="av-dd-role"></span>
      </div>
      <div class="av-dd-sep"></div>
      <a class="av-dd-item" href="/">🏠 Home</a>
      <a class="av-dd-item" href="/schemes">🌾 Schemes</a>
      <a class="av-dd-item" href="/weather">🌤️ Weather</a>
      <a class="av-dd-item" href="/disease_detection">🔬 Disease Detection</a>
      <div class="av-dd-sep" id="av-admin-sep" style="display:none"></div>
      <a class="av-dd-item" href="/admin" id="av-admin-link" style="display:none">📊 Admin Dashboard</a>
      <div class="av-dd-sep"></div>
      <a class="av-dd-item logout" href="/logout">🚪 Logout</a>
    </div>
  `;
  document.body.appendChild(wrap);

  const circle   = document.getElementById('av-circle');
  const dropdown = document.getElementById('av-dropdown');

  // Toggle dropdown
  circle.addEventListener('click', e => {
    e.stopPropagation();
    dropdown.classList.toggle('open');
  });
  document.addEventListener('click', () => dropdown.classList.remove('open'));
  dropdown.addEventListener('click', e => e.stopPropagation());

  // ── Auth check ────────────────────────────────────────────
  fetch('/api/auth-status', {credentials: 'include'})
    .then(r => r.json())
    .then(data => {
      if (!data.logged_in) {
        // Not logged in
        circle.textContent = '👤';
        circle.style.background = 'rgba(100,120,100,.7)';
        circle.title = 'Login';
        circle.onclick = () => {
          window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname);
        };

        if (PROTECTED || ADMIN_ONLY) {
          window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname);
        }
        return;
      }

      // Logged in — populate circle and dropdown
      const name    = data.name  || 'User';
      const isAdmin = data.role  === 'admin';
      const letter  = name.charAt(0).toUpperCase();

      circle.textContent = letter;
      if (isAdmin) circle.classList.add('admin-circle');

      document.getElementById('av-dd-name').textContent = name;
      const roleEl = document.getElementById('av-dd-role');
      roleEl.textContent  = isAdmin ? '📊 Admin' : '👨‍🌾 Farmer';
      roleEl.className    = 'av-dd-role ' + (isAdmin ? 'av-role-admin' : 'av-role-farmer');

      if (isAdmin) {
        document.getElementById('av-admin-link').style.display = 'flex';
        document.getElementById('av-admin-sep').style.display  = 'block';
      }

      // Admin-only guard
      if (ADMIN_ONLY && !isAdmin) {
        window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname);
      }
    })
    .catch(() => {
      // API unreachable — show guest circle
      circle.textContent = '👤';
      if (PROTECTED || ADMIN_ONLY) {
        window.location.href = '/login?next=' + encodeURIComponent(window.location.pathname);
      }
    });
})();
