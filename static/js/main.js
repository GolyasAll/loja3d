(() => {
  const csrf = document.querySelector('meta[name="csrf"]').content;

  /* ---- bolinha + login ---- */
  const dot = document.getElementById('dot');
  const dlg = document.getElementById('login');
  const form = document.getElementById('login-form');
  const erro = document.getElementById('login-erro');

  dot.addEventListener('click', () => {
    if (dot.dataset.admin === '1') return (location.href = dot.dataset.url);
    erro.textContent = '';
    dlg.showModal();
    form.usuario.focus();
  });
  document.getElementById('login-cancel').addEventListener('click', () => dlg.close());
  dlg.addEventListener('click', e => { if (e.target === dlg) dlg.close(); });

  form.addEventListener('submit', async e => {
    e.preventDefault();
    erro.textContent = '';
    try {
      const r = await fetch('/admin/login', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF': csrf },
        body: JSON.stringify({ usuario: form.usuario.value, senha: form.senha.value })
      });
      const d = await r.json();
      if (d.ok) return (location.href = d.url);
      erro.textContent = d.erro || 'Não foi possível entrar.';
    } catch {
      erro.textContent = 'Sem conexão. Tente de novo.';
    }
    form.senha.value = '';
    dlg.classList.remove('tremer'); void dlg.offsetWidth; dlg.classList.add('tremer');
  });

  /* ---- hero: peça sendo impressa ---- */
  const stack = document.getElementById('stack');
  if (stack) {
    const total = 34, reduzido = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const largura = i => {               // perfil de um vaso
      const t = i / (total - 1);
      return 38 + 30 * Math.sin(t * Math.PI * 1.15) * (1 - t * .35) + 10 * Math.sin(t * 14);
    };
    const printer = document.getElementById('printer'), nozzle = document.getElementById('nozzle');
    for (let i = 0; i < total; i++) {
      const l = document.createElement('div');
      l.className = 'layer';
      l.style.width = largura(i) + '%';
      l.style.animationDelay = reduzido ? '0s' : (.5 + i * .09) + 's';
      stack.appendChild(l);
    }
    if (!reduzido) {
      const camada = stack.firstElementChild;
      const estilo = getComputedStyle(camada);
      const passo = parseFloat(estilo.height) + parseFloat(estilo.marginTop);
      let i = 0;
      const t0 = setInterval(() => {
        nozzle.style.bottom = (12 + i * passo) + 'px';
        if (++i > total) { clearInterval(t0); nozzle.classList.add('fim'); }
      }, 90);
      nozzle.style.bottom = '12px';
    } else nozzle.classList.add('fim');
  }

  /* ---- galeria do produto ---- */
  const foto = document.getElementById('foto-principal');
  document.querySelectorAll('.mini').forEach(b => b.addEventListener('click', () => {
    foto.style.opacity = 0;
    setTimeout(() => { foto.src = b.dataset.src; foto.style.opacity = 1; }, 150);
    document.querySelectorAll('.mini').forEach(m => m.classList.toggle('on', m === b));
  }));

  /* ---- admin: confirmar exclusão, remover foto, prévia ---- */
  document.querySelectorAll('form[data-confirm]').forEach(f =>
    f.addEventListener('submit', e => { if (!confirm(f.dataset.confirm)) e.preventDefault(); }));

  document.querySelectorAll('[data-del]').forEach(b => b.addEventListener('click', async () => {
    if (!confirm('Remover esta foto?')) return;
    const r = await fetch(b.dataset.del, { method: 'POST', headers: { 'X-CSRF': csrf } });
    if (r.ok) {
      const el = document.getElementById(b.dataset.target);
      el.classList.add('sai'); setTimeout(() => el.remove(), 260);
    }
  }));

  const input = document.getElementById('arquivos'), previas = document.getElementById('previas');
  if (input) input.addEventListener('change', () => {
    previas.innerHTML = '';
    [...input.files].forEach(f => {
      const im = document.createElement('img');
      im.src = URL.createObjectURL(f); im.alt = f.name;
      previas.appendChild(im);
    });
  });

  /* ---- admin: categorias em tags ---- */
  const categoryInput = document.getElementById('category-input');
  if (categoryInput) {
    const categoryList = document.getElementById('category-list');
    const categoryValues = document.getElementById('category-values');
    let categories = [...categoryList.querySelectorAll('.tag-item > span')]
      .map(tag => tag.textContent.trim());

    const renderCategories = () => {
      categoryList.replaceChildren();
      categories.forEach((category, index) => {
        const tag = document.createElement('span');
        tag.className = 'tag-item';
        const name = document.createElement('span');
        name.textContent = category;
        const remove = document.createElement('button');
        remove.className = 'tag-remove';
        remove.type = 'button';
        remove.textContent = '×';
        remove.setAttribute('aria-label', `Remover categoria ${category}`);
        remove.addEventListener('click', () => {
          categories.splice(index, 1);
          renderCategories();
          categoryInput.focus();
        });
        tag.append(name, remove);
        categoryList.appendChild(tag);
      });
      categoryValues.value = categories.join(', ');
    };

    const addCategories = value => {
      value.split(',').map(category => category.trim()).filter(Boolean).forEach(category => {
        if (!categories.some(existing => existing.toLowerCase() === category.toLowerCase())) {
          categories.push(category);
        }
      });
      renderCategories();
    };

    categoryInput.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ',') {
        event.preventDefault();
        addCategories(categoryInput.value);
        categoryInput.value = '';
      } else if (event.key === 'Backspace' && !categoryInput.value && categories.length) {
        categories.pop();
        renderCategories();
      }
    });
    categoryInput.addEventListener('input', () => {
      if (!categoryInput.value.includes(',')) return;
      const parts = categoryInput.value.split(',');
      categoryInput.value = parts.pop();
      addCategories(parts.join(','));
    });
    categoryInput.form.addEventListener('submit', () => {
      if (categoryInput.value.trim()) addCategories(categoryInput.value);
    });
    renderCategories();
  }
})();
