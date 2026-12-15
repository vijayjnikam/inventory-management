<template>
  <div class="restocking">
    <div class="page-header">
      <h2>{{ t('restocking.title') }}</h2>
      <p>{{ t('restocking.description') }}</p>
    </div>

    <div v-if="loading" class="loading">{{ t('common.loading') }}</div>
    <div v-else-if="error" class="error">{{ error }}</div>
    <div v-else-if="candidates.length === 0" class="card empty-state">
      {{ t('restocking.noRecommendations') }}
    </div>
    <div v-else>
      <div class="card budget-card">
        <div class="budget-header">
          <label for="budget-slider" class="budget-label">{{ t('restocking.budget') }}</label>
          <span class="budget-value">{{ money(budget) }}</span>
        </div>
        <input
          id="budget-slider"
          v-model.number="budget"
          type="range"
          min="0"
          :max="maxBudget"
          step="1000"
          class="budget-slider"
        />
        <div class="budget-range">
          <span>{{ money(0) }}</span>
          <span>{{ money(maxBudget) }}</span>
        </div>
      </div>

      <div class="stats-grid">
        <div class="stat-card info">
          <div class="stat-label">{{ t('restocking.budget') }}</div>
          <div class="stat-value">{{ money(budget) }}</div>
        </div>
        <div class="stat-card warning">
          <div class="stat-label">{{ t('restocking.selectedTotal') }}</div>
          <div class="stat-value">{{ money(selectedTotal) }}</div>
        </div>
        <div class="stat-card success">
          <div class="stat-label">{{ t('restocking.remaining') }}</div>
          <div class="stat-value">{{ money(remaining) }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">{{ t('restocking.itemsSelected') }}</div>
          <div class="stat-value">{{ selectedItems.length }} / {{ candidates.length }}</div>
        </div>
      </div>

      <div class="card">
        <div class="card-header action-header">
          <h3 class="card-title">{{ t('restocking.title') }}</h3>
          <button
            class="place-order-btn"
            :disabled="selectedItems.length === 0 || submitting"
            @click="placeOrder"
          >
            {{ submitting ? t('restocking.placing') : t('restocking.placeOrder') }}
          </button>
        </div>

        <div v-if="submitError" class="error submit-message">{{ submitError }}</div>
        <div v-if="placedOrder" class="confirmation submit-message">
          <strong>{{ t('restocking.orderPlaced') }}</strong>
          <span>{{ t('restocking.orderId') }}: {{ placedOrder.id }}</span>
          <span>{{ t('restocking.expectedDelivery') }}: {{ formatDate(placedOrder.expected_delivery_date) }}</span>
          <router-link to="/orders">{{ t('restocking.viewOrders') }}</router-link>
        </div>

        <div class="table-container">
          <table>
            <thead>
              <tr>
                <th>{{ t('restocking.table.sku') }}</th>
                <th>{{ t('restocking.table.itemName') }}</th>
                <th>{{ t('restocking.table.trend') }}</th>
                <th>{{ t('restocking.table.quantity') }}</th>
                <th>{{ t('restocking.table.unitCost') }}</th>
                <th>{{ t('restocking.table.lineTotal') }}</th>
                <th>{{ t('restocking.table.leadTime') }}</th>
                <th>{{ t('restocking.table.status') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr
                v-for="item in candidates"
                :key="item.item_sku"
              >
                <td><strong>{{ item.item_sku }}</strong></td>
                <td>{{ item.item_name }}</td>
                <td>
                  <span :class="['badge', item.trend]">{{ t(`trends.${item.trend}`) }}</span>
                </td>
                <td>{{ item.quantity }}</td>
                <td>{{ money(item.unit_cost, 2) }}</td>
                <td><strong>{{ money(item.lineCost) }}</strong></td>
                <td>{{ item.lead_time_days }}</td>
                <td>
                  <span :class="['badge', selectedSkus.has(item.item_sku) ? 'success' : 'low']">
                    {{ selectedSkus.has(item.item_sku) ? t('restocking.included') : t('restocking.excluded') }}
                  </span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>
  </div>
</template>

<script>
import { ref, computed, onMounted } from 'vue'
import { api } from '../api'
import { useI18n } from '../composables/useI18n'
import { formatCurrencyWithDecimals } from '../utils/currency'

export default {
  name: 'Restocking',
  setup() {
    const { t, currentCurrency, currentLocale } = useI18n()

    const loading = ref(true)
    const error = ref(null)
    const forecasts = ref([])
    const budget = ref(0)
    const submitting = ref(false)
    const submitError = ref(null)
    const placedOrder = ref(null)

    const money = (amount, decimals = 0) =>
      formatCurrencyWithDecimals(amount, currentCurrency.value, decimals)

    // Items whose demand is forecast to grow, in priority order:
    // increasing trend first, then largest gap.
    const candidates = computed(() => {
      return forecasts.value
        .filter(f => f.forecasted_demand > f.current_demand)
        .map(f => {
          const quantity = f.forecasted_demand - f.current_demand
          return { ...f, quantity, lineCost: quantity * f.unit_cost }
        })
        .sort((a, b) => {
          const aInc = a.trend === 'increasing' ? 1 : 0
          const bInc = b.trend === 'increasing' ? 1 : 0
          if (aInc !== bInc) return bInc - aInc
          return b.quantity - a.quantity
        })
    })

    const maxBudget = computed(() => {
      const total = candidates.value.reduce((sum, c) => sum + c.lineCost, 0)
      return Math.ceil(total / 1000) * 1000
    })

    const selectedItems = computed(() => {
      let left = budget.value
      const chosen = []
      // Skip (rather than stop at) an item that doesn't fit, so cheaper
      // lower-priority items further down the list can still use the leftover budget.
      for (const item of candidates.value) {
        if (item.lineCost <= left) {
          chosen.push(item)
          left -= item.lineCost
        }
      }
      return chosen
    })

    const selectedSkus = computed(() => new Set(selectedItems.value.map(i => i.item_sku)))
    const selectedTotal = computed(() => selectedItems.value.reduce((s, i) => s + i.lineCost, 0))
    const remaining = computed(() => budget.value - selectedTotal.value)

    const formatDate = (value) => {
      const d = new Date(value)
      if (isNaN(d.getTime())) return value || ''
      return d.toLocaleDateString(currentLocale.value === 'ja' ? 'ja-JP' : 'en-US', {
        year: 'numeric', month: 'short', day: 'numeric'
      })
    }

    const loadForecasts = async () => {
      try {
        loading.value = true
        error.value = null
        forecasts.value = await api.getDemandForecasts()
        budget.value = Math.round(maxBudget.value / 2 / 1000) * 1000
      } catch (err) {
        error.value = 'Failed to load demand forecasts: ' + err.message
      } finally {
        loading.value = false
      }
    }

    const placeOrder = async () => {
      if (selectedItems.value.length === 0 || submitting.value) return
      submitting.value = true
      submitError.value = null
      placedOrder.value = null
      try {
        placedOrder.value = await api.createRestockOrder({
          items: selectedItems.value.map(i => ({
            item_sku: i.item_sku,
            item_name: i.item_name,
            quantity: i.quantity,
            unit_cost: i.unit_cost,
            lead_time_days: i.lead_time_days
          })),
          budget: budget.value
        })
      } catch (err) {
        submitError.value = err.response?.data?.detail || err.message
      } finally {
        submitting.value = false
      }
    }

    onMounted(loadForecasts)

    return {
      t,
      loading,
      error,
      budget,
      maxBudget,
      candidates,
      selectedItems,
      selectedSkus,
      selectedTotal,
      remaining,
      submitting,
      submitError,
      placedOrder,
      money,
      formatDate,
      placeOrder
    }
  }
}
</script>

<style scoped>
.budget-card {
  padding: 1.5rem;
  margin-bottom: 1.5rem;
}

.budget-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  margin-bottom: 0.75rem;
}

.budget-label {
  font-size: 0.875rem;
  font-weight: 600;
  color: #64748b;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

.budget-value {
  font-size: 1.5rem;
  font-weight: 700;
  color: #0f172a;
}

.budget-slider {
  width: 100%;
  accent-color: #3b82f6;
}

.budget-range {
  display: flex;
  justify-content: space-between;
  font-size: 0.813rem;
  color: #64748b;
}

.action-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.place-order-btn {
  background: #0f172a;
  color: white;
  border: none;
  border-radius: 6px;
  padding: 0.5rem 1.25rem;
  font-size: 0.875rem;
  font-weight: 600;
  cursor: pointer;
}

.place-order-btn:hover:not(:disabled) {
  background: #1e293b;
}

.place-order-btn:disabled {
  background: #cbd5e1;
  cursor: not-allowed;
}

.submit-message {
  margin: 0 1.5rem 1rem;
}

.confirmation {
  display: flex;
  flex-wrap: wrap;
  gap: 1.25rem;
  align-items: center;
  padding: 0.75rem 1rem;
  background: #d1fae5;
  border: 1px solid #10b981;
  border-radius: 8px;
  color: #065f46;
}

.confirmation a {
  color: #2563eb;
  font-weight: 600;
}


.empty-state {
  padding: 2rem;
  text-align: center;
  color: #64748b;
}
</style>
