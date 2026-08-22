const loginForm = document.querySelector('#login-form');
const loginError = document.querySelector('#login-error');

loginForm.addEventListener('submit', async event => {
  event.preventDefault();
  loginError.hidden = true;
  const button = loginForm.querySelector('button');
  button.disabled = true;
  button.querySelector('span').textContent = 'Signing in...';
  try {
    const response = await fetch('/api/auth/login', {
      method: 'POST',
      body: new FormData(loginForm),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error || 'Login failed.');
    window.location.href = data.redirect;
  } catch (error) {
    loginError.textContent = error.message;
    loginError.hidden = false;
  } finally {
    button.disabled = false;
    button.querySelector('span').textContent = 'Log in';
  }
});
