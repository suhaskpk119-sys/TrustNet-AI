document.getElementById('verify-files')?.addEventListener('click', async function () {
  const panel = document.getElementById('checks');
  panel.textContent = 'Reading stored files…';
  this.disabled = true;
  try {
    const response = await fetch(this.dataset.url, {cache: 'no-store'});
    if (!response.ok) throw new Error();
    const {files} = await response.json();
    panel.replaceChildren();
    for (const file of files) {
      const line = document.createElement('p');
      const status = document.createElement('strong');
      status.textContent = file.status;
      status.style.color = file.status === 'Unchanged' ? '#55eac8' : '#ffc578';
      line.append(status, ' · ', file.filename);
      if (file.status === 'Unverified') line.append(' (no upload fingerprint)');
      panel.append(line);
    }
  } catch {
    panel.textContent = 'Check failed. Refresh the page and sign in again.';
  } finally {
    this.disabled = false;
  }
});
