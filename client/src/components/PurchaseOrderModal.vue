<template>
  <Teleport to="body">
    <Transition name="modal">
      <div v-if="isOpen && backlogItem" class="modal-overlay" @click="close">
        <div class="modal-container" @click.stop>
          <div class="modal-header">
            <h3 class="modal-title">{{ mode === 'view' ? 'Purchase Order' : 'Create Purchase Order' }}</h3>
            <button class="close-button" @click="close" aria-label="Close">
              <svg width="20" height="20" viewBox="0 0 20 20" fill="none">
                <path d="M15 5L5 15M5 5L15 15" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>
              </svg>
            </button>
          </div>

          <!-- View mode -->
          <template v-if="mode === 'view'">
            <div class="modal-body">
              <div v-if="loading" class="state-message">Loading purchase order...</div>
              <div v-else-if="error" class="error-message">{{ error }}</div>
              <div v-else-if="purchaseOrder" class="info-grid">
                <div class="info-item">
                  <div class="info-label">PO ID</div>
                  <div class="info-value mono">{{ purchaseOrder.id }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Status</div>
                  <div class="info-value"><span class="badge">{{ purchaseOrder.status || 'N/A' }}</span></div>
                </div>
                <div class="info-item">
                  <div class="info-label">Supplier</div>
                  <div class="info-value">{{ purchaseOrder.supplier_name }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Quantity</div>
                  <div class="info-value">{{ purchaseOrder.quantity }} units</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Unit Cost</div>
                  <div class="info-value">{{ formatMoney(purchaseOrder.unit_cost) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Total</div>
                  <div class="info-value">{{ formatMoney(viewTotal) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Expected Delivery</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.expected_delivery_date) }}</div>
                </div>
                <div class="info-item">
                  <div class="info-label">Created</div>
                  <div class="info-value">{{ formatDate(purchaseOrder.created_at || purchaseOrder.created_date) }}</div>
                </div>
                <div class="info-item full">
                  <div class="info-label">Notes</div>
                  <div class="info-value">{{ purchaseOrder.notes || 'None' }}</div>
                </div>
              </div>
            </div>
            <div class="modal-footer">
              <button class="btn-secondary" @click="close">Close</button>
            </div>
          </template>

          <!-- Create mode -->
          <form v-else @submit.prevent="submit" novalidate>
            <div class="modal-body">
              <div class="item-summary">
                <div class="item-name">{{ backlogItem.item_name }}</div>
                <div class="item-sku">SKU: {{ backlogItem.item_sku }} &middot; Shortage: {{ shortage }} units</div>
              </div>

              <div class="form-grid">
                <label class="field full">
                  <span class="info-label">Supplier</span>
                  <input v-model.trim="form.supplier_name" type="text" required :disabled="submitting" />
                </label>
                <label class="field">
                  <span class="info-label">Quantity</span>
                  <input v-model.number="form.quantity" type="number" min="1" step="1" required :disabled="submitting" />
                </label>
                <label class="field">
                  <span class="info-label">Unit Cost</span>
                  <input v-model.number="form.unit_cost" type="number" min="0.01" step="0.01" required :disabled="submitting" />
                </label>
                <label class="field full">
                  <span class="info-label">Expected Delivery Date</span>
                  <input v-model="form.expected_delivery_date" type="date" required :disabled="submitting" />
                </label>
                <label class="field full">
                  <span class="info-label">Notes (optional)</span>
                  <textarea v-model="form.notes" rows="3" :disabled="submitting"></textarea>
                </label>
              </div>

              <div class="total-row">Total: <strong>{{ formatMoney(formTotal) }}</strong></div>
              <div v-if="error" class="error-message">{{ error }}</div>
            </div>
            <div class="modal-footer">
              <button type="button" class="btn-secondary" @click="close" :disabled="submitting">Cancel</button>
              <button type="submit" class="btn-primary" :disabled="submitting">
                {{ submitting ? 'Creating...' : 'Create Purchase Order' }}
              </button>
            </div>
          </form>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<script setup>
import { ref, reactive, computed, watch } from 'vue'
import { api } from '../api'

const props = defineProps({
  isOpen: { type: Boolean, default: false },
  backlogItem: { type: Object, default: null },
  mode: { type: String, default: 'create' } // 'create' | 'view'
})

const emit = defineEmits(['close', 'po-created'])

const loading = ref(false)
const submitting = ref(false)
const error = ref(null)
const purchaseOrder = ref(null)

const form = reactive({
  supplier_name: '',
  quantity: 1,
  unit_cost: null,
  expected_delivery_date: '',
  notes: ''
})

// Backlog items have no explicit shortage field; derive it from needed - available.
const shortage = computed(() => {
  const item = props.backlogItem
  if (!item) return 0
  return Math.max(0, (item.quantity_needed || 0) - (item.quantity_available || 0))
})

const formTotal = computed(() => (Number(form.quantity) || 0) * (Number(form.unit_cost) || 0))
const viewTotal = computed(() => {
  const po = purchaseOrder.value
  if (!po) return 0
  // Prefer server-provided total; fall back to computing it.
  return po.total_cost ?? po.total ?? (po.quantity || 0) * (po.unit_cost || 0)
})

const resetForm = () => {
  form.supplier_name = ''
  form.quantity = shortage.value || 1
  form.unit_cost = null
  form.expected_delivery_date = ''
  form.notes = ''
}

const loadPO = async () => {
  loading.value = true
  error.value = null
  purchaseOrder.value = null
  try {
    purchaseOrder.value = await api.getPurchaseOrderByBacklogItem(props.backlogItem.id)
  } catch (err) {
    // 404 means no PO exists yet for this backlog item
    error.value = err.response?.status === 404
      ? 'No purchase order found for this item.'
      : 'Failed to load purchase order.'
    console.error('Load PO error:', err)
  } finally {
    loading.value = false
  }
}

// Re-initialise each time the modal opens (or the target item/mode changes).
watch(
  () => [props.isOpen, props.backlogItem?.id, props.mode],
  () => {
    if (!props.isOpen || !props.backlogItem) return
    error.value = null
    if (props.mode === 'view') {
      loadPO()
    } else {
      resetForm()
    }
  },
  { immediate: true }
)

const submit = async () => {
  if (!form.supplier_name) { error.value = 'Supplier is required.'; return }
  if (!Number.isInteger(form.quantity) || form.quantity < 1) { error.value = 'Quantity must be a whole number of at least 1.'; return }
  if (!(form.unit_cost > 0)) { error.value = 'Unit cost must be greater than 0.'; return }
  if (!form.expected_delivery_date || isNaN(new Date(form.expected_delivery_date).getTime())) {
    error.value = 'A valid expected delivery date is required.'
    return
  }

  submitting.value = true
  error.value = null
  try {
    const created = await api.createPurchaseOrder({
      backlog_item_id: props.backlogItem.id,
      supplier_name: form.supplier_name,
      quantity: form.quantity,
      unit_cost: form.unit_cost,
      expected_delivery_date: form.expected_delivery_date,
      notes: form.notes || null
    })
    emit('po-created', created)
    close()
  } catch (err) {
    error.value = err.response?.data?.detail && typeof err.response.data.detail === 'string'
      ? err.response.data.detail
      : 'Failed to create purchase order.'
    console.error('Create PO error:', err)
  } finally {
    submitting.value = false
  }
}

const close = () => emit('close')

const formatMoney = (value) =>
  Number(value || 0).toLocaleString('en-US', { style: 'currency', currency: 'USD' })

const formatDate = (dateString) => {
  if (!dateString) return 'N/A'
  const date = new Date(dateString)
  if (isNaN(date.getTime())) return 'N/A'
  // A bare 'YYYY-MM-DD' string is parsed as UTC midnight, so formatting in local time
  // shows the previous day in timezones behind UTC. Format in UTC for date-only values.
  const dateOnly = /^\d{4}-\d{2}-\d{2}$/.test(dateString)
  return date.toLocaleDateString('en-US', {
    year: 'numeric', month: 'long', day: 'numeric',
    ...(dateOnly && { timeZone: 'UTC' })
  })
}
</script>

<style scoped>
.modal-overlay {
  position: fixed;
  top: 0;
  left: 0;
  right: 0;
  bottom: 0;
  background: rgba(0, 0, 0, 0.5);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 2000;
  padding: 1rem;
}

.modal-container {
  background: white;
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.15);
  max-width: 600px;
  width: 100%;
  max-height: 90vh;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.modal-container form {
  display: flex;
  flex-direction: column;
  min-height: 0;
  flex: 1;
}

.modal-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.modal-title {
  font-size: 1.25rem;
  font-weight: 700;
  color: #0f172a;
  letter-spacing: -0.025em;
}

.close-button {
  background: none;
  border: none;
  color: #64748b;
  cursor: pointer;
  padding: 0.5rem;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  transition: all 0.15s ease;
}

.close-button:hover {
  background: #f1f5f9;
  color: #0f172a;
}

.modal-body {
  flex: 1;
  overflow-y: auto;
  padding: 2rem;
}

.item-summary {
  padding-bottom: 1rem;
  margin-bottom: 1.5rem;
  border-bottom: 1px solid #e2e8f0;
}

.item-name {
  font-size: 1.125rem;
  font-weight: 700;
  color: #0f172a;
}

.item-sku {
  font-size: 0.875rem;
  color: #64748b;
  margin-top: 0.25rem;
}

.form-grid,
.info-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 1.25rem;
}

.field,
.info-item {
  display: flex;
  flex-direction: column;
  gap: 0.5rem;
}

.full {
  grid-column: 1 / -1;
}

.info-label {
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
}

.info-value {
  font-size: 0.938rem;
  color: #0f172a;
  font-weight: 500;
}

.info-value.mono {
  font-family: 'Monaco', 'Courier New', monospace;
  color: #2563eb;
}

.badge {
  display: inline-block;
  padding: 0.25rem 0.625rem;
  border-radius: 6px;
  background: #dbeafe;
  color: #1e40af;
  font-size: 0.813rem;
  font-weight: 600;
  text-transform: capitalize;
}

input,
textarea {
  padding: 0.625rem 0.75rem;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 0.938rem;
  font-family: inherit;
  color: #0f172a;
}

input:focus,
textarea:focus {
  outline: none;
  border-color: #64748b;
}

.total-row {
  margin-top: 1.25rem;
  font-size: 0.938rem;
  color: #64748b;
}

.total-row strong {
  color: #0f172a;
}

.state-message {
  color: #64748b;
  text-align: center;
  padding: 1rem 0;
}

.error-message {
  margin-top: 1rem;
  padding: 0.75rem 1rem;
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  color: #991b1b;
  font-size: 0.875rem;
}

.modal-footer {
  padding: 1.5rem;
  border-top: 1px solid #e2e8f0;
  display: flex;
  justify-content: flex-end;
  gap: 0.75rem;
}

.btn-secondary,
.btn-primary {
  padding: 0.625rem 1.25rem;
  border-radius: 8px;
  font-weight: 500;
  font-size: 0.875rem;
  cursor: pointer;
  transition: all 0.15s ease;
  font-family: inherit;
}

.btn-secondary {
  background: #f1f5f9;
  border: 1px solid #e2e8f0;
  color: #334155;
}

.btn-secondary:hover:not(:disabled) {
  background: #e2e8f0;
  border-color: #cbd5e1;
}

.btn-primary {
  background: #0f172a;
  border: 1px solid #0f172a;
  color: white;
}

.btn-primary:hover:not(:disabled) {
  background: #1e293b;
}

.btn-secondary:disabled,
.btn-primary:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

/* Modal transition animations */
.modal-enter-active,
.modal-leave-active {
  transition: opacity 0.2s ease;
}

.modal-enter-from,
.modal-leave-to {
  opacity: 0;
}

.modal-enter-active .modal-container,
.modal-leave-active .modal-container {
  transition: transform 0.2s ease;
}

.modal-enter-from .modal-container,
.modal-leave-to .modal-container {
  transform: scale(0.95);
}
</style>
