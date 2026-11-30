// --- 1. Хранилище и константы ---
const STORAGE_TASKS = 'focus_tasks';
const STORAGE_SESSIONS = 'focus_sessions';
const STORAGE_STREAK = 'focus_streak';
let SESSION_DURATION = 25 * 60

function loadTasks() {
  return JSON.parse(localStorage.getItem(STORAGE_TASKS) || '[]');
}
function saveTasks(tasks) {
  localStorage.setItem(STORAGE_TASKS, JSON.stringify(tasks));
}
function loadSessions() {
  return JSON.parse(localStorage.getItem(STORAGE_SESSIONS) || '[]');
}
function saveSessions(sessions) {
  localStorage.setItem(STORAGE_SESSIONS, JSON.stringify(sessions));
}
function loadStreak() {
  return JSON.parse(localStorage.getItem(STORAGE_STREAK) || '{"current":0,"lastDate":null}');
}
function saveStreak(streak) {
  localStorage.setItem(STORAGE_STREAK, JSON.stringify(streak));
}

// --- 2. Состояние ---
let selectedTaskId = null;
let timerState = {
  remaining: SESSION_DURATION,
  isRunning: false,
  intervalId: null,
  elapsedSeconds: 0 // Для живой статистики
};

// --- 3. Элементы DOM ---
const taskListEl = document.getElementById('task-list');
const emptyTasksEl = document.getElementById('empty-tasks');
const timerDisplay = document.getElementById('timer-display');
const timerTaskLabel = document.getElementById('timer-task-label');
const btnStart = document.getElementById('btn-start');
const btnPause = document.getElementById('btn-pause');
const btnFinish = document.getElementById('btn-finish');

// --- 4. Вспомогательные функции времени ---
function formatDurationExact(seconds) {
  const m = Math.floor(seconds / 60);
  const s = seconds % 60;
  if (m === 0) return `${s} сек`;
  if (s === 0) return `${m} мин`;
  return `${m} мин ${s} сек`;
}

function formatTime(seconds) {
  const m = Math.floor(seconds / 60).toString().padStart(2, '0');
  const s = (seconds % 60).toString().padStart(2, '0');
  return `${m}:${s}`;
}

// --- 5. Отрисовка и удаление задач ---
function escapeHtml(text) {
  const div = document.createElement('div');
  div.textContent = text;
  return div.innerHTML;
}

function renderTasks() {
  const tasks = loadTasks();
  taskListEl.innerHTML = '';

  if (tasks.length === 0) {
    emptyTasksEl.style.display = 'block';
    return;
  }
  emptyTasksEl.style.display = 'none';

  tasks.forEach(task => {
    const li = document.createElement('li');
    li.dataset.id = task.id;
    if (task.id === selectedTaskId) li.classList.add('selected');
    if (task.completed) li.classList.add('done');

    const priorityNames = { high: 'Высокий', medium: 'Средний', low: 'Низкий' };

    li.innerHTML = `
      <span class="task-title">${escapeHtml(task.title)}</span>
      <span class="priority-badge priority-${task.priority}">${priorityNames[task.priority]}</span>
      <span class="task-time">${formatDurationExact(task.totalTime)}</span>
      <button class="delete-btn" title="Удалить">✕</button>
    `;

    // Выбор задачи (повторный клик снимает выбор)
    li.addEventListener('click', (e) => {
      if (e.target.classList.contains('delete-btn')) return;
      
      if (selectedTaskId === task.id) {
        selectedTaskId = null;
      } else {
        selectedTaskId = task.id;
      }
      
      renderTasks();
      updateTimerLabel();
    });

    // Удаление задачи
    li.querySelector('.delete-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      deleteTask(task.id);
    });

    taskListEl.appendChild(li);
  });
}

function deleteTask(id) {
  const tasks = loadTasks().filter(t => t.id !== id);
  saveTasks(tasks);
  if (selectedTaskId === id) {
    selectedTaskId = null;
    updateTimerLabel();
  }
  renderTasks();
}

// --- 6. Добавление задачи ---
document.getElementById('task-form').addEventListener('submit', (e) => {
  e.preventDefault();
  const input = document.getElementById('task-input');
  const priority = document.getElementById('task-priority').value;
  const title = input.value.trim();

  if (!title) return;

  const tasks = loadTasks();
  tasks.push({
    id: Date.now(),
    title: title,
    priority: priority,
    totalTime: 0,
    completed: false
  });
  saveTasks(tasks);
  input.value = '';
  renderTasks();
});

// --- 7. Логика таймера ---
function updateTimerDisplay() {
  timerDisplay.textContent = formatTime(timerState.remaining);
}

function updateTimerLabel() {
  if (!selectedTaskId) {
    timerTaskLabel.textContent = 'Задача не выбрана';
    return;
  }
  const task = loadTasks().find(t => t.id === selectedTaskId);
  timerTaskLabel.textContent = task ? `Задача: ${task.title}` : 'Задача не выбрана';
}

function startTimer() {
  if (timerState.isRunning) return;
  if (!selectedTaskId) {
    alert('Сначала выберите задачу из списка.');
    return;
  }
  timerState.isRunning = true;
  btnStart.disabled = true;
  btnPause.disabled = false;
  btnFinish.disabled = false;

  timerState.intervalId = setInterval(() => {
    timerState.remaining--;
    timerState.elapsedSeconds++; // Увеличиваем счетчик для живой статистики
    updateTimerDisplay();
    renderStatsLive(); // Обновляем статистику на лету
    
    if (timerState.remaining <= 0) {
      completeSession();
    }
  }, 1000);
}

function pauseTimer() {
  clearInterval(timerState.intervalId);
  timerState.isRunning = false;
  btnStart.disabled = false;
  btnPause.disabled = true;
}

function finishTimer() {
  // Просто всегда завершаем сессию и записываем время, без проверок
  completeSession();
}
function resetTimer() {
  clearInterval(timerState.intervalId);
  timerState.isRunning = false;
  timerState.remaining = SESSION_DURATION;
  timerState.elapsedSeconds = 0; // Сбрасываем живой счетчик
  updateTimerDisplay();
  btnStart.disabled = false;
  btnPause.disabled = true;
  btnFinish.disabled = true;
  renderStats(); // Возвращаем статистику к сохраненным значениям
}

btnStart.addEventListener('click', startTimer);
btnPause.addEventListener('click', pauseTimer);
btnFinish.addEventListener('click', finishTimer);

// --- 8. Завершение сессии и Статистика ---
function completeSession() {
  const elapsed = SESSION_DURATION - timerState.remaining;
  const taskId = selectedTaskId;

  // Записываем сессию
  const sessions = loadSessions();
  sessions.push({
    id: Date.now(),
    taskId: taskId,
    startedAt: new Date(Date.now() - elapsed * 1000).toISOString(),
    duration: elapsed,
    completed: true
  });
  saveSessions(sessions);

  // Засчитываем время задаче
  const tasks = loadTasks();
  const task = tasks.find(t => t.id === taskId);
  if (task) {
    task.totalTime = (task.totalTime || 0) + elapsed;
  }
  saveTasks(tasks);

  updateStreak();
  resetTimer();
  renderTasks();
  renderStats();
  renderAchievements();
  updateTimerLabel();
}

function getTodayTotal() {
  const today = new Date().toDateString();
  return loadSessions()
    .filter(s => new Date(s.startedAt).toDateString() === today)
    .reduce((sum, s) => sum + s.duration, 0);
}

function getWeekTotal() {
  const weekAgo = Date.now() - 6 * 24 * 60 * 60 * 1000;
  return loadSessions()
    .filter(s => new Date(s.startedAt).getTime() >= weekAgo)
    .reduce((sum, s) => sum + s.duration, 0);
}

function renderStats() {
  document.getElementById('stat-today').textContent = formatDurationExact(getTodayTotal());
  document.getElementById('stat-week').textContent = formatDurationExact(getWeekTotal());
}

// Функция для "живого" обновления статистики во время тиканья таймера
function renderStatsLive() {
  // Берем сохраненное время из базы + текущие секунды, которые тикают прямо сейчас
  const currentToday = getTodayTotal() + timerState.elapsedSeconds;
  const currentWeek = getWeekTotal() + timerState.elapsedSeconds;
  
  document.getElementById('stat-today').textContent = formatDurationExact(currentToday);
  document.getElementById('stat-week').textContent = formatDurationExact(currentWeek);
}

// --- 9. Достижения (Streak) ---
function updateStreak() {
  const streak = loadStreak();
  const today = new Date().toDateString();
  if (streak.lastDate === today) return;

  const yesterday = new Date(Date.now() - 86400000).toDateString();
  streak.current = streak.lastDate === yesterday ? streak.current + 1 : 1;
  streak.lastDate = today;
  saveStreak(streak);
}

function renderAchievements() {
  const streak = loadStreak();
  document.getElementById('streak-display').textContent =
    `🔥 Серия: ${streak.current} ${pluralDays(streak.current)} подряд`;

  const achievements = [
    { id: 'first', label: '🌱 Первая сессия', unlocked: loadSessions().length >= 1 },
    { id: 'three', label: '🔥 3 дня подряд', unlocked: streak.current >= 3 },
    { id: 'week', label: '🏆 Неделя фокуса', unlocked: streak.current >= 7 },
    { id: 'hour', label: '⏰ Час концентрации', unlocked: getWeekTotal() >= 3600 }
  ];

  const list = document.getElementById('achievements-list');
  list.innerHTML = '';
  achievements.forEach(a => {
    const li = document.createElement('li');
    li.textContent = a.label;
    if (!a.unlocked) li.classList.add('locked');
    list.appendChild(li);
  });
}

function pluralDays(n) {
  if (n % 10 === 1 && n % 100 !== 11) return 'день';
  if ([2, 3, 4].includes(n % 10) && ![12, 13, 14].includes(n % 100)) return 'дня';
  return 'дней';
}
// --- Настройка длительности таймера ---
const inputMinutes = document.getElementById('timer-minutes');
const btnSetTimer = document.getElementById('btn-set-timer');

btnSetTimer.addEventListener('click', () => {
  // Если таймер уже запущен, менять длительность нельзя
  if (timerState.isRunning) {
    alert('Сначала остановите таймер, чтобы изменить длительность.');
    return;
  }

  let minutes = parseInt(inputMinutes.value, 10);
  
  // Проверка на корректность ввода (от 1 до 180 минут)
  if (isNaN(minutes) || minutes < 1) minutes = 1;
  if (minutes > 180) minutes = 180;
  
  // Обновляем переменную и текущее состояние
  SESSION_DURATION = minutes * 60;
  timerState.remaining = SESSION_DURATION;
  
  // Обновляем отображение
  inputMinutes.value = minutes; // Округляем в поле ввода
  updateTimerDisplay();
});

// --- 10. Запуск приложения ---
renderTasks();
renderStats();
renderAchievements();
updateTimerDisplay();
updateTimerLabel();