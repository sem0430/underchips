function updateWallet(newBalance) {
  const el = document.getElementById('wallet-amount');
  if (!el) return;
  el.textContent = newBalance;
  el.classList.remove('tick');
  void el.offsetWidth; // restart animation
  el.classList.add('tick');
}

function chipPreset(inputId, value) {
  const input = document.getElementById(inputId);
  if (input) input.value = value;
}
