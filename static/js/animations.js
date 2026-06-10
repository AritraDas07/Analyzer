// GSAP Entrance Animations
document.addEventListener('DOMContentLoaded', () => {
    // Page load fade in
    gsap.from('main', {
        duration: 0.6,
        y: 20,
        opacity: 0,
        ease: 'power3.out'
    });

    // Staggered card reveals
    gsap.from('.premium-card', {
        duration: 0.6,
        y: 30,
        opacity: 0,
        stagger: 0.08,
        ease: 'power3.out',
        delay: 0.2
    });

    // Animate numbers
    const statNumbers = document.querySelectorAll('.stat-number');
    statNumbers.forEach(num => {
        const target = parseFloat(num.getAttribute('data-target'));
        if (!isNaN(target)) {
            gsap.to(num, {
                innerHTML: target,
                duration: 1.5,
                snap: { innerHTML: 1 },
                ease: 'power1.inOut',
                onUpdate: function() {
                    // format if needed, simple int for now
                }
            });
        }
    });
});

// Toast notification helper
window.showToast = function(message, type = 'success') {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;

    const toast = document.createElement('div');
    toast.className = `glass flex items-center w-full max-w-xs p-4 space-x-3 text-white rounded-lg shadow toast-enter mb-3 border-l-4 ${type === 'success' ? 'border-emerald-500' : 'border-rose-500'}`;
    
    let icon = type === 'success' ? '<i class="fa-solid fa-check-circle text-emerald-500"></i>' : '<i class="fa-solid fa-exclamation-circle text-rose-500"></i>';

    toast.innerHTML = `
        <div class="inline-flex items-center justify-center flex-shrink-0 w-8 h-8 rounded-lg bg-white/10">
            ${icon}
        </div>
        <div class="ml-3 text-sm font-normal">${message}</div>
        <button type="button" class="ml-auto -mx-1.5 -my-1.5 bg-transparent text-gray-400 hover:text-white rounded-lg p-1.5 inline-flex h-8 w-8" onclick="this.parentElement.remove()">
            <i class="fa-solid fa-times"></i>
        </button>
        <div class="absolute bottom-0 left-0 toast-progress"></div>
    `;

    toastContainer.appendChild(toast);

    setTimeout(() => {
        if(toast.parentElement) {
            toast.classList.remove('toast-enter');
            toast.classList.add('toast-exit');
            setTimeout(() => toast.remove(), 400);
        }
    }, 3000);
}
