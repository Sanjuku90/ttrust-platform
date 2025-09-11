// Ttrust Modern JavaScript Features
class TtrustApp {
    constructor() {
        this.init();
    }

    init() {
        this.setupAnimations();
        this.setupCalculators();
        this.setupNotifications();
        this.setupCharts();
        this.setupMobileMenu();
    }

    // Animations on scroll
    setupAnimations() {
        const observerOptions = {
            threshold: 0.1,
            rootMargin: '0px 0px -50px 0px'
        };

        const observer = new IntersectionObserver((entries) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('slide-in-up');
                }
            });
        }, observerOptions);

        // Observe all cards
        document.querySelectorAll('.modern-card, .stat-card').forEach(card => {
            observer.observe(card);
        });
    }

    // Profit Calculator
    setupCalculators() {
        this.createProfitCalculator();
        this.createInvestmentSimulator();
    }

    createProfitCalculator() {
        const calculatorHTML = `
            <div class="modern-card p-6 mb-6">
                <h3 class="text-xl font-bold mb-4 flex items-center">
                    <i class="fas fa-calculator text-blue-500 mr-2"></i>
                    Calculateur de Profits
                </h3>
                <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                        <label class="block text-sm font-medium text-gray-700 mb-2">Montant d'investissement</label>
                        <input type="number" id="investment-amount" class="modern-input" placeholder="1000" min="0" step="0.01">
                    </div>
                    <div>
                        <label class="block text-sm font-medium text-gray-700 mb-2">Taux quotidien (%)</label>
                        <input type="number" id="daily-rate" class="modern-input" placeholder="5" min="0" max="100" step="0.01">
                    </div>
                    <div>
                        <label class="block text-sm font-medium text-gray-700 mb-2">Durée (jours)</label>
                        <input type="number" id="duration" class="modern-input" placeholder="30" min="1" step="1">
                    </div>
                    <div class="flex items-end">
                        <button onclick="ttrustApp.calculateProfit()" class="btn-modern btn-primary w-full">
                            <i class="fas fa-chart-line mr-2"></i>
                            Calculer
                        </button>
                    </div>
                </div>
                <div id="profit-result" class="mt-6 p-4 bg-gradient-to-r from-green-50 to-blue-50 rounded-lg hidden">
                    <h4 class="font-bold text-lg mb-2">Résultats du calcul</h4>
                    <div class="grid grid-cols-2 gap-4 text-sm">
                        <div>
                            <span class="text-gray-600">Profit quotidien:</span>
                            <span id="daily-profit" class="font-bold text-green-600"></span>
                        </div>
                        <div>
                            <span class="text-gray-600">Profit total:</span>
                            <span id="total-profit" class="font-bold text-green-600"></span>
                        </div>
                        <div>
                            <span class="text-gray-600">Montant final:</span>
                            <span id="final-amount" class="font-bold text-blue-600"></span>
                        </div>
                        <div>
                            <span class="text-gray-600">ROI total:</span>
                            <span id="total-roi" class="font-bold text-purple-600"></span>
                        </div>
                    </div>
                </div>
            </div>
        `;

        // Add calculator to dashboard if it exists
        const dashboard = document.querySelector('.dashboard-content');
        if (dashboard) {
            dashboard.insertAdjacentHTML('afterbegin', calculatorHTML);
        }
    }

    calculateProfit() {
        const amount = parseFloat(document.getElementById('investment-amount').value) || 0;
        const rate = parseFloat(document.getElementById('daily-rate').value) || 0;
        const days = parseInt(document.getElementById('duration').value) || 0;

        if (amount <= 0 || rate <= 0 || days <= 0) {
            this.showNotification('Veuillez remplir tous les champs correctement', 'warning');
            return;
        }

        const dailyRate = rate / 100;
        const dailyProfit = amount * dailyRate;
        const totalProfit = dailyProfit * days;
        const finalAmount = amount + totalProfit;
        const totalROI = (totalProfit / amount) * 100;

        document.getElementById('daily-profit').textContent = `$${dailyProfit.toFixed(2)}`;
        document.getElementById('total-profit').textContent = `$${totalProfit.toFixed(2)}`;
        document.getElementById('final-amount').textContent = `$${finalAmount.toFixed(2)}`;
        document.getElementById('total-roi').textContent = `${totalROI.toFixed(2)}%`;

        document.getElementById('profit-result').classList.remove('hidden');
        document.getElementById('profit-result').classList.add('slide-in-up');

        this.showNotification('Calcul effectué avec succès!', 'success');
    }

    createInvestmentSimulator() {
        const simulatorHTML = `
            <div class="modern-card p-6 mb-6">
                <h3 class="text-xl font-bold mb-4 flex items-center">
                    <i class="fas fa-chart-bar text-purple-500 mr-2"></i>
                    Simulateur d'Investissement
                </h3>
                <div class="mb-4">
                    <label class="block text-sm font-medium text-gray-700 mb-2">Montant initial</label>
                    <input type="range" id="sim-amount" class="w-full" min="100" max="100000" value="1000" step="100">
                    <div class="flex justify-between text-xs text-gray-500 mt-1">
                        <span>$100</span>
                        <span id="sim-amount-value" class="font-bold">$1,000</span>
                        <span>$100,000</span>
                    </div>
                </div>
                <div class="mb-4">
                    <label class="block text-sm font-medium text-gray-700 mb-2">Taux quotidien (%)</label>
                    <input type="range" id="sim-rate" class="w-full" min="1" max="50" value="5" step="0.1">
                    <div class="flex justify-between text-xs text-gray-500 mt-1">
                        <span>1%</span>
                        <span id="sim-rate-value" class="font-bold">5%</span>
                        <span>50%</span>
                    </div>
                </div>
                <div class="grid grid-cols-7 gap-2 text-xs">
                    <div class="text-center p-2 bg-gray-100 rounded">Jour</div>
                    <div class="text-center p-2 bg-gray-100 rounded">Capital</div>
                    <div class="text-center p-2 bg-gray-100 rounded">Profit</div>
                    <div class="text-center p-2 bg-gray-100 rounded">Total</div>
                    <div class="text-center p-2 bg-gray-100 rounded">ROI</div>
                    <div class="text-center p-2 bg-gray-100 rounded">Profit</div>
                    <div class="text-center p-2 bg-gray-100 rounded">Total</div>
                </div>
                <div id="sim-results" class="max-h-64 overflow-y-auto">
                    <!-- Results will be populated here -->
                </div>
            </div>
        `;

        const dashboard = document.querySelector('.dashboard-content');
        if (dashboard) {
            dashboard.insertAdjacentHTML('beforeend', simulatorHTML);
            this.setupSimulatorEvents();
        }
    }

    setupSimulatorEvents() {
        const amountSlider = document.getElementById('sim-amount');
        const rateSlider = document.getElementById('sim-rate');
        const amountValue = document.getElementById('sim-amount-value');
        const rateValue = document.getElementById('sim-rate-value');

        amountSlider.addEventListener('input', () => {
            amountValue.textContent = `$${parseInt(amountSlider.value).toLocaleString()}`;
            this.updateSimulator();
        });

        rateSlider.addEventListener('input', () => {
            rateValue.textContent = `${parseFloat(rateSlider.value).toFixed(1)}%`;
            this.updateSimulator();
        });

        this.updateSimulator();
    }

    updateSimulator() {
        const amount = parseInt(document.getElementById('sim-amount').value);
        const rate = parseFloat(document.getElementById('sim-rate').value) / 100;
        const results = document.getElementById('sim-results');
        
        let html = '';
        let currentAmount = amount;
        let totalProfit = 0;

        for (let day = 1; day <= 30; day++) {
            const dailyProfit = currentAmount * rate;
            totalProfit += dailyProfit;
            const roi = (totalProfit / amount) * 100;
            
            html += `
                <div class="grid grid-cols-7 gap-2 text-xs py-1 border-b border-gray-100">
                    <div class="text-center font-medium">${day}</div>
                    <div class="text-center">$${currentAmount.toFixed(0)}</div>
                    <div class="text-center text-green-600">$${dailyProfit.toFixed(2)}</div>
                    <div class="text-center font-bold">$${(currentAmount + dailyProfit).toFixed(0)}</div>
                    <div class="text-center text-blue-600">${roi.toFixed(1)}%</div>
                    <div class="text-center text-green-600">$${totalProfit.toFixed(2)}</div>
                    <div class="text-center font-bold text-purple-600">$${(amount + totalProfit).toFixed(0)}</div>
                </div>
            `;
            
            currentAmount += dailyProfit;
        }

        results.innerHTML = html;
    }

    // Enhanced Notifications
    setupNotifications() {
        this.createNotificationContainer();
    }

    createNotificationContainer() {
        const container = document.createElement('div');
        container.id = 'notification-container';
        container.className = 'fixed top-4 right-4 z-50 space-y-2';
        document.body.appendChild(container);
    }

    showNotification(message, type = 'info', duration = 5000) {
        const container = document.getElementById('notification-container');
        const notification = document.createElement('div');
        
        const colors = {
            success: 'bg-green-500',
            warning: 'bg-yellow-500',
            error: 'bg-red-500',
            info: 'bg-blue-500'
        };

        const icons = {
            success: 'fas fa-check-circle',
            warning: 'fas fa-exclamation-triangle',
            error: 'fas fa-times-circle',
            info: 'fas fa-info-circle'
        };

        notification.className = `flex items-center p-4 rounded-lg text-white shadow-lg transform translate-x-full transition-transform duration-300 ${colors[type]}`;
        notification.innerHTML = `
            <i class="${icons[type]} mr-3"></i>
            <span>${message}</span>
            <button onclick="this.parentElement.remove()" class="ml-4 text-white hover:text-gray-200">
                <i class="fas fa-times"></i>
            </button>
        `;

        container.appendChild(notification);

        // Animate in
        setTimeout(() => {
            notification.classList.remove('translate-x-full');
        }, 100);

        // Auto remove
        setTimeout(() => {
            notification.classList.add('translate-x-full');
            setTimeout(() => notification.remove(), 300);
        }, duration);
    }

    // Charts Setup
    setupCharts() {
        // This will be implemented when we add Chart.js
        console.log('Charts setup ready');
    }

    // Mobile Menu
    setupMobileMenu() {
        const menuButton = document.querySelector('.mobile-menu-button');
        const mobileMenu = document.querySelector('.mobile-menu');

        if (menuButton && mobileMenu) {
            menuButton.addEventListener('click', () => {
                mobileMenu.classList.toggle('hidden');
            });
        }
    }

    // Utility Functions
    formatCurrency(amount) {
        return new Intl.NumberFormat('fr-FR', {
            style: 'currency',
            currency: 'USD'
        }).format(amount);
    }

    formatNumber(number) {
        return new Intl.NumberFormat('fr-FR').format(number);
    }

    // Animate numbers
    animateNumber(element, start, end, duration = 1000) {
        const startTime = performance.now();
        const range = end - start;

        function updateNumber(currentTime) {
            const elapsed = currentTime - startTime;
            const progress = Math.min(elapsed / duration, 1);
            const current = start + (range * this.easeOutCubic(progress));
            
            element.textContent = this.formatNumber(Math.floor(current));
            
            if (progress < 1) {
                requestAnimationFrame(updateNumber.bind(this));
            }
        }

        requestAnimationFrame(updateNumber.bind(this));
    }

    easeOutCubic(t) {
        return 1 - Math.pow(1 - t, 3);
    }
}

// Initialize app when DOM is loaded
document.addEventListener('DOMContentLoaded', () => {
    window.ttrustApp = new TtrustApp();
});

// Add some global utility functions
window.showNotification = (message, type) => {
    if (window.ttrustApp) {
        window.ttrustApp.showNotification(message, type);
    }
};

window.calculateProfit = () => {
    if (window.ttrustApp) {
        window.ttrustApp.calculateProfit();
    }
};
