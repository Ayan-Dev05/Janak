document.addEventListener('DOMContentLoaded', () => {
  const sidebar = document.getElementById('sidebar');
  const toggleBtn = document.getElementById('sidebarToggle');
  if (toggleBtn && sidebar) {
    toggleBtn.addEventListener('click', () => {
      sidebar.classList.toggle('show');
    });
  }

  const themeBtn = document.getElementById('themeToggle');
  if (localStorage.getItem('ji_theme') === 'dark') {
    document.body.classList.add('dark-mode');
  }
  if (themeBtn) {
    themeBtn.addEventListener('click', () => {
      document.body.classList.toggle('dark-mode');
      localStorage.setItem(
        'ji_theme',
        document.body.classList.contains('dark-mode') ? 'dark' : 'light'
      );
    });
  }

  document.querySelectorAll('.toggle-password').forEach((btn) => {
    btn.addEventListener('click', () => {
      const input = document.getElementById(btn.dataset.target);
      if (!input) return;
      input.type = input.type === 'password' ? 'text' : 'password';
      btn.innerHTML = input.type === 'password'
        ? '<i class="fa fa-eye"></i>'
        : '<i class="fa fa-eye-slash"></i>';
    });
  });

  const attCanvas = document.getElementById('attChart');
  if (attCanvas && typeof Chart !== 'undefined') {
    const presentCount = Number(attCanvas.dataset.present || 0);
    const absentCount = Number(attCanvas.dataset.absent || 0);
    const pendingCount = Number(attCanvas.dataset.pending || 0);

    new Chart(attCanvas, {
      type: 'bar',
      data: {
        labels: ['Present Today', 'Absent Today', 'Pending Leaves'],
        datasets: [{
          label: 'Count',
          data: [presentCount, absentCount, pendingCount],
          backgroundColor: ['#16a34a', '#dc2626', '#f59e0b'],
          borderRadius: 6
        }]
      },
      options: {
        responsive: true,
        plugins: {
          legend: { display: false }
        },
        scales: {
          y: {
            beginAtZero: true,
            ticks: { precision: 0 }
          }
        }
      }
    });
  }
});
