// Chart.js global configurations
if(typeof Chart !== 'undefined') {
    Chart.defaults.color = '#CBD5E1';
    Chart.defaults.font.family = "'Inter', sans-serif";
    Chart.defaults.plugins.tooltip.backgroundColor = 'rgba(15, 23, 42, 0.9)';
    Chart.defaults.plugins.tooltip.titleColor = '#F8FAFC';
    Chart.defaults.plugins.tooltip.bodyColor = '#CBD5E1';
    Chart.defaults.plugins.tooltip.padding = 12;
    Chart.defaults.plugins.tooltip.cornerRadius = 8;
    Chart.defaults.plugins.tooltip.borderColor = 'rgba(99, 102, 241, 0.3)';
    Chart.defaults.plugins.tooltip.borderWidth = 1;
}

const ChartColors = {
    primary: '#6366F1',
    primaryHover: '#4F46E5',
    success: '#10B981',
    warning: '#F59E0B',
    danger: '#F43F5E',
    slate: '#475569'
};

window.renderHistogram = function(ctxId, labels, data, title) {
    const ctx = document.getElementById(ctxId);
    if(!ctx) return;
    
    new Chart(ctx, {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{
                label: title,
                data: data,
                backgroundColor: 'rgba(99, 102, 241, 0.8)',
                borderColor: ChartColors.primary,
                borderWidth: 1,
                borderRadius: 4
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                y: { beginAtZero: true, grid: { color: 'rgba(51, 65, 85, 0.5)' } },
                x: { grid: { display: false } }
            },
            animation: {
                y: { duration: 1500, easing: 'easeOutQuart' }
            }
        }
    });
}
