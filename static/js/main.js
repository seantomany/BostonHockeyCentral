/**
 * Boston Hockey Central - Main JavaScript
 * Author: Sean Tomany
 */

(function () {
    'use strict';

    // ===============================================
    // Loading State Management
    // ===============================================

    /**
     * Show loading overlay
     */
    function showLoading(message = 'Loading...') {
        const overlay = document.createElement('div');
        overlay.className = 'loading-overlay';
        overlay.id = 'loadingOverlay';
        overlay.innerHTML = `
            <div style="text-align: center; color: white;">
                <div class="loading-spinner"></div>
                <p style="margin-top: 20px; font-size: 18px;">${message}</p>
            </div>
        `;
        document.body.appendChild(overlay);
    }

    /**
     * Hide loading overlay
     */
    function hideLoading() {
        const overlay = document.getElementById('loadingOverlay');
        if (overlay) {
            overlay.remove();
        }
    }

    // ===============================================
    // Alert/Notification System
    // ===============================================

    /**
     * Show alert message
     */
    function showAlert(message, type = 'info', duration = 5000) {
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type}`;
        alertDiv.style.cssText = 'position: fixed; top: 20px; right: 20px; z-index: 10000; min-width: 300px; animation: slideIn 0.3s ease;';
        alertDiv.textContent = message;

        document.body.appendChild(alertDiv);

        // Auto-remove after duration
        if (duration > 0) {
            setTimeout(() => {
                alertDiv.style.animation = 'slideOut 0.3s ease';
                setTimeout(() => alertDiv.remove(), 300);
            }, duration);
        }

        return alertDiv;
    }

    // ===============================================
    // Page Load Handling
    // ===============================================

    document.addEventListener('DOMContentLoaded', function () {
        // Initialize DataTables if available
        if (typeof jQuery !== 'undefined' && jQuery.fn.DataTable) {
            initializeDataTables();
        }

        // Add smooth scrolling to anchor links
        initializeSmoothScrolling();

        // Initialize tabs if present
        initializeTabs();

        // Add form validation
        initializeFormValidation();

        // Log page load
        console.log('Boston Hockey Central loaded successfully');
    });

    // ===============================================
    // DataTables Initialization
    // ===============================================

    function initializeDataTables() {
        const tables = document.querySelectorAll('table:not(.no-datatable)');
        tables.forEach(table => {
            if (!jQuery.fn.DataTable.isDataTable(table)) {
                jQuery(table).DataTable({
                    pageLength: 25,
                    order: [[0, 'asc']],
                    responsive: true,
                    language: {
                        search: 'Search players:',
                        lengthMenu: 'Show _MENU_ players per page',
                        info: 'Showing _START_ to _END_ of _TOTAL_ players',
                        infoEmpty: 'No players found',
                        infoFiltered: '(filtered from _MAX_ total players)'
                    }
                });
            }
        });
    }

    // ===============================================
    // Smooth Scrolling
    // ===============================================

    function initializeSmoothScrolling() {
        document.querySelectorAll('a[href^="#"]').forEach(anchor => {
            anchor.addEventListener('click', function (e) {
                const href = this.getAttribute('href');
                if (href !== '#' && document.querySelector(href)) {
                    e.preventDefault();
                    document.querySelector(href).scrollIntoView({
                        behavior: 'smooth'
                    });
                }
            });
        });
    }

    // ===============================================
    // Tab System
    // ===============================================

    function initializeTabs() {
        const tabs = document.querySelectorAll('.tab');
        if (tabs.length === 0) return;

        tabs.forEach(tab => {
            tab.addEventListener('click', function () {
                const targetId = this.getAttribute('data-tab');

                // Remove active class from all tabs and contents
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));

                // Add active class to clicked tab and corresponding content
                this.classList.add('active');
                const targetContent = document.getElementById(targetId);
                if (targetContent) {
                    targetContent.classList.add('active');
                }
            });
        });
    }

    // ===============================================
    // Form Validation
    // ===============================================

    function initializeFormValidation() {
        const forms = document.querySelectorAll('form[data-validate]');
        forms.forEach(form => {
            form.addEventListener('submit', function (e) {
                const inputs = this.querySelectorAll('input[required], select[required]');
                let isValid = true;

                inputs.forEach(input => {
                    if (!input.value.trim()) {
                        isValid = false;
                        input.style.borderColor = '#c00';
                        showAlert('Please fill in all required fields', 'error');
                    } else {
                        input.style.borderColor = '';
                    }
                });

                if (!isValid) {
                    e.preventDefault();
                }
            });
        });
    }

    // ===============================================
    // AJAX Helper Functions
    // ===============================================

    /**
     * Make AJAX request with loading state
     */
    function fetchWithLoading(url, options = {}, loadingMessage = 'Loading...') {
        showLoading(loadingMessage);

        return fetch(url, options)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.json();
            })
            .catch(error => {
                console.error('Fetch error:', error);
                showAlert('An error occurred. Please try again.', 'error');
                throw error;
            })
            .finally(() => {
                hideLoading();
            });
    }

    // ===============================================
    // Player Comparison Enhancement
    // ===============================================

    // Enhanced player comparison with better error handling
    if (window.location.pathname.includes('/comparison')) {
        document.addEventListener('DOMContentLoaded', function () {
            const compareButton = document.querySelector('#compareButton');
            if (compareButton) {
                compareButton.addEventListener('click', function () {
                    const player1 = document.querySelector('#player1').value;
                    const player2 = document.querySelector('#player2').value;

                    if (!player1 || !player2) {
                        showAlert('Please select both players', 'warning');
                        return;
                    }

                    if (player1 === player2) {
                        showAlert('Please select two different players', 'warning');
                        return;
                    }

                    // The actual comparison logic should be here
                    // This is a placeholder for the enhancement
                });
            }
        });
    }

    // ===============================================
    // Export Functions to Global Scope
    // ===============================================

    window.BostonHockey = {
        showLoading,
        hideLoading,
        showAlert,
        fetchWithLoading
    };

})();

// ===============================================
// CSS Animations
// ===============================================

const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }

    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);
