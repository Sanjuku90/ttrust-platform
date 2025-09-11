// Ttrust API Helper Functions
class TtrustAPI {
    constructor() {
        this.baseURL = window.location.origin;
    }

    // Generic API call method
    async call(endpoint, method = 'GET', data = null) {
        const options = {
            method: method,
            headers: {
                'Content-Type': 'application/json',
            }
        };

        if (data) {
            options.body = JSON.stringify(data);
        }

        try {
            const response = await fetch(`${this.baseURL}${endpoint}`, options);
            const result = await response.json();
            
            if (!response.ok) {
                throw new Error(result.error || 'Une erreur est survenue');
            }
            
            return result;
        } catch (error) {
            console.error('API Error:', error);
            throw error;
        }
    }

    // Investment methods
    async investROI(planId, amount) {
        return this.call('/invest-roi', 'POST', {
            plan_id: planId,
            amount: amount
        });
    }

    async investStaking(planId, amount) {
        return this.call('/invest-staking', 'POST', {
            plan_id: planId,
            amount: amount
        });
    }

    async investProject(projectId, amount) {
        return this.call('/invest-project', 'POST', {
            project_id: projectId,
            amount: amount
        });
    }

    // Transaction methods
    async deposit(amount, method) {
        return this.call('/deposit', 'POST', {
            amount: amount,
            method: method
        });
    }

    async withdraw(amount, method) {
        return this.call('/withdraw', 'POST', {
            amount: amount,
            method: method
        });
    }

    // Support methods
    async createTicket(subject, message, category = 'general') {
        return this.call('/support/create-ticket', 'POST', {
            subject: subject,
            message: message,
            category: category
        });
    }

    async sendMessage(ticketId, message) {
        return this.call('/support/send-message', 'POST', {
            ticket_id: ticketId,
            message: message
        });
    }

    // Profile methods
    async updateProfile(data) {
        return this.call('/profile/update', 'POST', data);
    }

    // Notification methods
    async markNotificationAsRead(notificationId) {
        return this.call(`/notifications/${notificationId}/read`, 'POST');
    }

    async getNotifications() {
        return this.call('/notifications');
    }

    // Analytics methods
    async getAnalytics() {
        return this.call('/api/analytics');
    }

    async getInvestmentHistory() {
        return this.call('/api/investment-history');
    }

    // Utility methods
    formatCurrency(amount, currency = 'USD') {
        return new Intl.NumberFormat('fr-FR', {
            style: 'currency',
            currency: currency
        }).format(amount);
    }

    formatDate(date) {
        return new Intl.DateTimeFormat('fr-FR', {
            year: 'numeric',
            month: 'long',
            day: 'numeric',
            hour: '2-digit',
            minute: '2-digit'
        }).format(new Date(date));
    }

    // Real-time updates
    startRealTimeUpdates() {
        // This would connect to WebSocket or use polling
        setInterval(() => {
            this.updateDashboard();
        }, 30000); // Update every 30 seconds
    }

    async updateDashboard() {
        try {
            const analytics = await this.getAnalytics();
            this.updateDashboardData(analytics);
        } catch (error) {
            console.error('Failed to update dashboard:', error);
        }
    }

    updateDashboardData(data) {
        // Update balance
        const balanceElement = document.querySelector('.balance-amount');
        if (balanceElement && data.balance) {
            balanceElement.textContent = this.formatCurrency(data.balance);
        }

        // Update active investments count
        const investmentsElement = document.querySelector('.investments-count');
        if (investmentsElement && data.activeInvestments) {
            investmentsElement.textContent = data.activeInvestments;
        }

        // Update total profits
        const profitsElement = document.querySelector('.total-profits');
        if (profitsElement && data.totalProfits) {
            profitsElement.textContent = this.formatCurrency(data.totalProfits);
        }
    }
}

// Initialize API
window.ttrustAPI = new TtrustAPI();

// Global helper functions
window.investROI = async (planId, amount) => {
    try {
        const result = await window.ttrustAPI.investROI(planId, amount);
        window.showNotification(result.message, 'success');
        return result;
    } catch (error) {
        window.showNotification(error.message, 'error');
        throw error;
    }
};

window.investStaking = async (planId, amount) => {
    try {
        const result = await window.ttrustAPI.investStaking(planId, amount);
        window.showNotification(result.message, 'success');
        return result;
    } catch (error) {
        window.showNotification(error.message, 'error');
        throw error;
    }
};

window.deposit = async (amount, method) => {
    try {
        const result = await window.ttrustAPI.deposit(amount, method);
        window.showNotification(result.message, 'success');
        return result;
    } catch (error) {
        window.showNotification(error.message, 'error');
        throw error;
    }
};

window.withdraw = async (amount, method) => {
    try {
        const result = await window.ttrustAPI.withdraw(amount, method);
        window.showNotification(result.message, 'success');
        return result;
    } catch (error) {
        window.showNotification(error.message, 'error');
        throw error;
    }
};
