for (const b of document.querySelectorAll('button[data-copy]')) b.addEventListener('click', async () => {
  const t = b.parentElement.querySelector('textarea'), say = b.textContent;
  try { await navigator.clipboard.writeText(t.value); b.textContent = 'Copied'; setTimeout(() => { b.textContent = say }, 2500) }
  catch { t.hidden = false; t.focus(); t.select(); b.textContent = 'Now copy the marked text' }
});
