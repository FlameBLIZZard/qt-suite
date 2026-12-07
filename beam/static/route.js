/* Beam (30-round loop): how this device reaches the PC, as a badge on the connection chip.
   Wi-Fi (home network), Tailscale (away from home) or USB (cable, adb reverse on port 7787). Nothing on the PC itself. */
(() => {
  const chip = document.getElementById('linkChip');
  if (!chip) return;
  const h = location.hostname, port = location.port;
  const isTs = /^100\.(6[4-9]|[7-9]\d|1[01]\d|12[0-7])\./.test(h) || /\.ts\.net$/i.test(h);
  const isUsb = (h === '127.0.0.1' || h === 'localhost') && port === '7787';
  const isPc = !isUsb && (h === '127.0.0.1' || h === 'localhost');
  if (isPc) return;
  const route = isUsb ? ['usb', 'USB', 'Through the USB cable'] : isTs ? ['ts', 'Tailscale', 'Away from home, through Tailscale'] : ['wifi', 'Wi-Fi', 'On your home network'];
  const ICON = {
    wifi: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2.5 9a14 14 0 0 1 19 0M6 12.6a9 9 0 0 1 12 0M9.4 16a4 4 0 0 1 5.2 0"/><circle cx="12" cy="19.2" r="1.3"/></svg>',
    ts: '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="5" cy="12" r="2.2"/><circle cx="12" cy="12" r="2.2"/><circle cx="19" cy="12" r="2.2"/><circle cx="12" cy="5" r="2.2"/><circle cx="12" cy="19" r="2.2"/></svg>',
    usb: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3v15M12 3l-2.5 3M12 3l2.5 3M7 9v3l5 3 5-3V8"/><circle cx="12" cy="19.5" r="1.6"/></svg>',
  };
  const b = document.createElement('span');
  b.className = 'route route-' + route[0];
  b.title = route[2];
  b.innerHTML = ICON[route[0]] + '<em>' + route[1] + '</em>';
  chip.appendChild(b);
  chip.title = route[2];
  document.documentElement.dataset.route = route[0];
})();
