/* ==========================================================================
   Lumina Social Media Platform — Vanilla JS (Fetch API, CSRF, UI Polish)
   ========================================================================== */

(function () {
  'use strict';

  /* ---------- CSRF Helper ---------- */
  function getCookie(name) {
    const cookies = document.cookie ? document.cookie.split(';') : [];
    for (let i = 0; i < cookies.length; i++) {
      const cookie = cookies[i].trim();
      if (cookie.startsWith(name + '=')) {
        return decodeURIComponent(cookie.substring(name.length + 1));
      }
    }
    return '';
  }

  function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return (meta && meta.getAttribute('content')) || getCookie('csrftoken');
  }

  /* ---------- Toast Notifications ---------- */
  const TOAST_ICONS = {
    success: 'bi-check-circle-fill',
    error: 'bi-exclamation-circle-fill',
    warning: 'bi-exclamation-triangle-fill',
    info: 'bi-info-circle-fill',
  };

  function getToastContainer() {
    let container = document.getElementById('toast-container');
    if (!container) {
      container = document.createElement('div');
      container.id = 'toast-container';
      container.className = 'toast-container';
      document.body.appendChild(container);
    }
    return container;
  }

  function showToast(message, type = 'info') {
    const container = getToastContainer();
    const normalized = TOAST_ICONS[type] ? type : 'info';
    const toast = document.createElement('div');
    toast.className = `toast toast-${normalized}`;
    toast.setAttribute('role', 'status');

    const icon = document.createElement('i');
    icon.className = `bi ${TOAST_ICONS[normalized]} toast-icon`;

    const text = document.createElement('span');
    text.className = 'toast-message';
    text.textContent = message;

    const closeBtn = document.createElement('button');
    closeBtn.type = 'button';
    closeBtn.className = 'toast-close';
    closeBtn.setAttribute('aria-label', 'Close notification');
    closeBtn.innerHTML = '<i class="bi bi-x-lg"></i>';
    closeBtn.addEventListener('click', () => dismissToast(toast));

    toast.appendChild(icon);
    toast.appendChild(text);
    toast.appendChild(closeBtn);
    container.appendChild(toast);

    setTimeout(() => dismissToast(toast), 4200);
  }

  function dismissToast(toast) {
    if (!toast || toast.classList.contains('fade-out')) return;
    toast.classList.add('fade-out');
    setTimeout(() => toast.remove(), 260);
  }

  window.showToast = showToast;

  // Auto-dismiss server-rendered Django message toasts
  document.querySelectorAll('.toast[data-auto-dismiss="true"]').forEach((toast) => {
    const close = toast.querySelector('.toast-close');
    if (close) close.addEventListener('click', () => dismissToast(toast));
    setTimeout(() => dismissToast(toast), 4500);
  });

  /* ---------- Post Dropdown Menus ---------- */
  document.addEventListener('click', (e) => {
    const toggle = e.target.closest('[data-dropdown-toggle]');
    document.querySelectorAll('.post-dropdown.open').forEach((menu) => {
      if (!toggle || menu.id !== toggle.getAttribute('data-dropdown-toggle')) {
        menu.classList.remove('open');
      }
    });
    if (toggle) {
      const targetMenu = document.getElementById(toggle.getAttribute('data-dropdown-toggle'));
      if (targetMenu) targetMenu.classList.toggle('open');
    }
  });

  /* ---------- Delete Confirmation Modal ---------- */
  const deleteModal = document.getElementById('delete-modal');
  const deleteModalTitle = document.getElementById('delete-modal-title');
  const deleteModalText = document.getElementById('delete-modal-text');
  const deleteModalForm = document.getElementById('delete-modal-form');
  const deleteModalCancel = document.getElementById('delete-modal-cancel');

  function openDeleteModal(actionUrl, title, message) {
    if (!deleteModal || !deleteModalForm) return;
    deleteModalForm.action = actionUrl;
    if (deleteModalTitle) deleteModalTitle.textContent = title || 'Delete item?';
    if (deleteModalText) deleteModalText.textContent = message || 'This action cannot be undone.';
    deleteModal.classList.add('open');
  }

  function closeDeleteModal() {
    if (deleteModal) deleteModal.classList.remove('open');
  }

  if (deleteModalCancel) deleteModalCancel.addEventListener('click', closeDeleteModal);
  if (deleteModal) {
    deleteModal.addEventListener('click', (e) => {
      if (e.target === deleteModal) closeDeleteModal();
    });
  }
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') closeDeleteModal();
  });

  document.addEventListener('click', (e) => {
    const trigger = e.target.closest('[data-confirm-delete]');
    if (!trigger) return;
    e.preventDefault();
    const url = trigger.getAttribute('data-delete-url');
    const title = trigger.getAttribute('data-delete-title') || 'Delete post?';
    const message = trigger.getAttribute('data-delete-message') || 'This post and its comments will be permanently removed.';
    openDeleteModal(url, title, message);
  });

  /* ---------- Dynamic Like / Unlike (Fetch API) ---------- */
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.js-like-btn');
    if (!btn || btn.disabled) return;
    e.preventDefault();

    const url = btn.getAttribute('data-like-url');
    if (!url) return;

    btn.disabled = true;
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Accept': 'application/json',
        },
        credentials: 'same-origin',
      });

      if (!response.ok) {
        throw new Error('Could not update like status.');
      }

      const data = await response.json();
      const postId = btn.getAttribute('data-post-id');
      const icon = btn.querySelector('i');

      btn.classList.toggle('liked', data.liked);
      btn.setAttribute('aria-pressed', data.liked ? 'true' : 'false');
      if (icon) {
        icon.className = data.liked ? 'bi bi-heart-fill' : 'bi bi-heart';
      }

      btn.classList.remove('animate');
      void btn.offsetWidth; // trigger reflow for replay
      btn.classList.add('animate');

      const countEls = document.querySelectorAll(`[data-like-count="${postId}"]`);
      countEls.forEach((el) => {
        el.textContent = data.likes_count === 1 ? '1 like' : `${data.likes_count} likes`;
      });
    } catch (err) {
      showToast(err.message || 'Something went wrong while liking this post.', 'error');
    } finally {
      btn.disabled = false;
    }
  });

  /* ---------- Dynamic Follow / Unfollow (Fetch API) ---------- */
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.js-follow-btn');
    if (!btn || btn.disabled) return;
    e.preventDefault();

    const url = btn.getAttribute('data-follow-url');
    const username = btn.getAttribute('data-username');
    if (!url) return;

    btn.disabled = true;
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Accept': 'application/json',
        },
        credentials: 'same-origin',
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not update follow status.');
      }

      // Update every follow button for this username on the page
      document.querySelectorAll(`.js-follow-btn[data-username="${CSS.escape(username)}"]`).forEach((b) => {
        b.classList.toggle('following', data.following);
        b.classList.toggle('btn-primary', !data.following);
        b.classList.toggle('btn-secondary', data.following);
        b.textContent = data.following ? 'Following' : 'Follow';
      });

      // Update follower count for the target user (profile page)
      document.querySelectorAll(`[data-followers-count="${CSS.escape(username)}"]`).forEach((el) => {
        el.textContent = data.followers_count;
      });

      // Update current user's following count if visible
      document.querySelectorAll('[data-current-following-count]').forEach((el) => {
        el.textContent = data.current_user_following_count;
      });

      if (data.message) {
        showToast(data.message, 'success');
      }
    } catch (err) {
      showToast(err.message || 'Could not update follow status.', 'error');
    } finally {
      btn.disabled = false;
    }
  });

  /* ---------- Dynamic Add Comment (Fetch API) ---------- */
  document.addEventListener('submit', async (e) => {
    const form = e.target.closest('.js-comment-form');
    if (!form) return;
    e.preventDefault();

    const input = form.querySelector('input[name="text"]');
    const submitBtn = form.querySelector('button[type="submit"]');
    const text = input ? input.value.trim() : '';
    if (!text) {
      showToast('Please write a comment before posting.', 'warning');
      if (input) input.focus();
      return;
    }

    if (submitBtn) submitBtn.disabled = true;
    try {
      const formData = new FormData(form);
      const response = await fetch(form.action, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Accept': 'application/json',
        },
        body: formData,
        credentials: 'same-origin',
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not post comment.');
      }

      const postId = form.getAttribute('data-post-id');
      const list = document.querySelector(`[data-comments-list="${postId}"]`);
      if (list) {
        const emptyHint = list.querySelector('.js-no-comments');
        if (emptyHint) emptyHint.remove();
        list.appendChild(buildCommentElement(data.comment));
      }

      document.querySelectorAll(`[data-comment-count="${postId}"]`).forEach((el) => {
        el.textContent = data.comments_count;
      });

      if (input) input.value = '';
      showToast('Comment posted!', 'success');
    } catch (err) {
      showToast(err.message || 'Could not post comment.', 'error');
    } finally {
      if (submitBtn) submitBtn.disabled = false;
    }
  });

  function buildCommentElement(c) {
    const item = document.createElement('div');
    item.className = 'comment-item';
    item.setAttribute('data-comment-id', c.id);

    const content = document.createElement('div');
    content.className = 'comment-content';

    const author = document.createElement('a');
    author.href = c.author_url;
    author.className = 'comment-author';
    author.textContent = c.author;

    const textNode = document.createTextNode(c.text);

    const meta = document.createElement('span');
    meta.className = 'comment-meta';
    meta.textContent = c.created_at;

    content.appendChild(author);
    content.appendChild(textNode);
    content.appendChild(meta);
    item.appendChild(content);

    if (c.can_delete) {
      const delBtn = document.createElement('button');
      delBtn.type = 'button';
      delBtn.className = 'comment-delete-btn js-delete-comment-btn';
      delBtn.setAttribute('data-delete-url', c.delete_url);
      delBtn.setAttribute('data-comment-id', c.id);
      delBtn.setAttribute('data-post-id', c.post_id);
      delBtn.setAttribute('title', 'Delete comment');
      delBtn.setAttribute('aria-label', 'Delete comment');
      delBtn.innerHTML = '<i class="bi bi-trash3"></i>';
      item.appendChild(delBtn);
    }

    return item;
  }

  /* ---------- Dynamic Delete Comment (Fetch API) ---------- */
  document.addEventListener('click', async (e) => {
    const btn = e.target.closest('.js-delete-comment-btn');
    if (!btn || btn.disabled) return;
    e.preventDefault();

    const url = btn.getAttribute('data-delete-url');
    const commentId = btn.getAttribute('data-comment-id');
    const postId = btn.getAttribute('data-post-id');
    if (!url) return;

    btn.disabled = true;
    try {
      const response = await fetch(url, {
        method: 'POST',
        headers: {
          'X-CSRFToken': getCsrfToken(),
          'X-Requested-With': 'XMLHttpRequest',
          'Accept': 'application/json',
        },
        credentials: 'same-origin',
      });

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || 'Could not delete comment.');
      }

      const el = document.querySelector(`[data-comment-id="${commentId}"]`);
      if (el) el.remove();

      document.querySelectorAll(`[data-comment-count="${postId}"]`).forEach((countEl) => {
        countEl.textContent = data.comments_count;
      });

      showToast('Comment deleted.', 'info');
    } catch (err) {
      showToast(err.message || 'Could not delete comment.', 'error');
      btn.disabled = false;
    }
  });

  /* ---------- Image Upload Previews ---------- */
  document.querySelectorAll('input[data-preview-target]').forEach((input) => {
    const previewContainer = document.getElementById(input.getAttribute('data-preview-target'));
    const dropzone = input.closest('.upload-dropzone');

    input.addEventListener('change', () => {
      const file = input.files && input.files[0];
      if (!file) return;
      if (!file.type.startsWith('image/')) {
        showToast('Please select a valid image file (PNG, JPG, GIF, WebP).', 'error');
        input.value = '';
        return;
      }
      const reader = new FileReader();
      reader.onload = (ev) => {
        if (!previewContainer) return;
        if (previewContainer.tagName === 'IMG') {
          previewContainer.src = ev.target.result;
        } else {
          previewContainer.classList.remove('d-none');
          previewContainer.innerHTML = `<img src="${ev.target.result}" alt="Selected image preview">`;
        }
      };
      reader.readAsDataURL(file);
    });

    if (dropzone) {
      ['dragenter', 'dragover'].forEach((evt) => {
        dropzone.addEventListener(evt, () => dropzone.classList.add('dragover'));
      });
      ['dragleave', 'drop'].forEach((evt) => {
        dropzone.addEventListener(evt, () => dropzone.classList.remove('dragover'));
      });
    }
  });

  /* ---------- Focus Comment Input from Action Button ---------- */
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('[data-focus-target]');
    if (!btn) return;
    const target = document.getElementById(btn.getAttribute('data-focus-target'));
    if (target) target.focus();
  });
})();
