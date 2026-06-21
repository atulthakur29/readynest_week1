// App State Management
let gridPage = 1;
let gridPerPage = 25;
let gridSearch = '';
let gridSortCol = '';
let gridSortDir = 'asc';
let columnTypes = {};
let columnsList = [];
let datasetLoaded = false;

// Initialize Page
document.addEventListener('DOMContentLoaded', () => {
  initNavigation();
  initDragAndDrop();
  initGridControls();
  initCleaningOperations();
  initVisualizerUI();
  
  // Demo data loader button
  document.getElementById('btnLoadDemo').addEventListener('click', loadDemoDataset);
  
  // History controls
  document.getElementById('btnUndo').addEventListener('click', undoLastOperation);
  document.getElementById('btnRedo').addEventListener('click', redoLastOperation);
  document.getElementById('btnTimelineUndo').addEventListener('click', undoLastOperation);
  document.getElementById('btnTimelineRedo').addEventListener('click', redoLastOperation);
  
  // Reset Upload Button
  document.getElementById('btnResetUpload').addEventListener('click', resetToUploader);
  
  // Global key bindings (Ctrl+Z, Ctrl+Y)
  window.addEventListener('keydown', (e) => {
    if (datasetLoaded) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') {
        e.preventDefault();
        undoLastOperation();
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') {
        e.preventDefault();
        redoLastOperation();
      }
    }
  });

  // Initialize Lucide Icons
  lucide.createIcons();
});

// Toast System
function showToast(message, type = 'success') {
  const container = document.getElementById('toastContainer');
  const toast = document.createElement('div');
  toast.className = `toast ${type}`;
  
  let iconName = 'check-circle2';
  if (type === 'error') iconName = 'alert-circle';
  if (type === 'info') iconName = 'info';
  
  toast.innerHTML = `
    <i data-lucide="${iconName}"></i>
    <span>${message}</span>
  `;
  container.appendChild(toast);
  lucide.createIcons({ attrs: { class: 'toast-icon' } });
  
  // Auto remove
  setTimeout(() => {
    toast.style.animation = 'slideIn 0.3s cubic-bezier(0.175, 0.885, 0.32, 1.275) reverse forwards';
    setTimeout(() => toast.remove(), 300);
  }, 4000);
}

// Loading Overlay Controls
function showLoading(text = 'Processing Dataset...') {
  document.getElementById('loadingText').textContent = text;
  document.getElementById('loadingOverlay').style.display = 'flex';
}

function hideLoading() {
  document.getElementById('loadingOverlay').style.display = 'none';
}

// NAVIGATION
function initNavigation() {
  const navItems = document.querySelectorAll('.nav-item');
  navItems.forEach(item => {
    item.addEventListener('click', () => {
      if (item.classList.contains('disabled')) return;
      
      const targetTab = item.getAttribute('data-target');
      
      // Update active nav item
      navItems.forEach(n => n.classList.remove('active'));
      item.classList.add('active');
      
      // Update active tab panel
      const panels = document.querySelectorAll('.view-panel');
      panels.forEach(p => p.classList.remove('active'));
      
      const targetPanel = document.getElementById(targetTab);
      targetPanel.classList.add('active');
      
      // Update header title based on tab
      updateHeaderTitle(targetTab);
    });
  });
}

function updateHeaderTitle(tabId) {
  const titleMap = {
    'dashboardTab': 'Dashboard & Diagnostics',
    'gridTab': 'Interactive Data Explorer',
    'cleanTab': 'Data Cleaning Operations',
    'visualizeTab': 'Data Visualization & Graphs',
    'exportTab': 'Recipe Log & Export Workspace'
  };
  document.getElementById('headerTitle').textContent = titleMap[tabId] || 'Workspace';
}

// Enable Workspace Navigation
function enableWorkspace() {
  datasetLoaded = true;
  document.getElementById('uploaderScreen').style.display = 'none';
  document.getElementById('topHeader').style.display = 'flex';
  document.getElementById('sidebarFooter').style.display = 'block';
  
  const navItems = document.querySelectorAll('.nav-item');
  navItems.forEach(item => item.classList.remove('disabled'));
  
  // Switch to dashboard tab
  document.getElementById('navDashboard').click();
}

function resetToUploader() {
  datasetLoaded = false;
  document.getElementById('uploaderScreen').style.display = 'flex';
  document.getElementById('topHeader').style.display = 'none';
  document.getElementById('sidebarFooter').style.display = 'none';
  
  const navItems = document.querySelectorAll('.nav-item');
  navItems.forEach(item => {
    if (item.id !== 'navDashboard') {
      item.classList.add('disabled');
    }
  });
  
  // Reset file uploader input
  document.getElementById('fileInput').value = '';
  showToast('Workspace reset. Upload a new dataset to begin.', 'info');
}

// DRAG & DROP FILE UPLOAD
function initDragAndDrop() {
  const dropZone = document.getElementById('dropZone');
  const fileInput = document.getElementById('fileInput');

  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropZone.classList.add('dragover');
    }, false);
  });

  ['dragleave', 'drop'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      dropZone.classList.remove('dragover');
    }, false);
  });

  dropZone.addEventListener('drop', (e) => {
    const dt = e.dataTransfer;
    const files = dt.files;
    if (files.length > 0) {
      handleUploadedFile(files[0]);
    }
  });

  fileInput.addEventListener('change', () => {
    if (fileInput.files.length > 0) {
      handleUploadedFile(fileInput.files[0]);
    }
  });
}

// Post uploaded file to backend
async function handleUploadedFile(file) {
  const formData = new FormData();
  formData.append('file', file);

  showLoading(`Reading & parsing '${file.name}'...`);
  
  try {
    const res = await fetch('/api/upload', {
      method: 'POST',
      body: formData
    });
    const data = await res.json();
    
    if (data.success) {
      document.getElementById('loadedFilename').textContent = data.filename;
      updateState(data);
      enableWorkspace();
      showToast(`Successfully loaded ${file.name}!`, 'success');
    } else {
      showToast(data.error || 'Failed to load file.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Failed to connect to backend server.', 'error');
  } finally {
    hideLoading();
  }
}

// Load Demo Dataset
async function loadDemoDataset() {
  showLoading('Generating dirty customer demo dataset...');
  
  try {
    const res = await fetch('/api/load-demo', { method: 'POST' });
    const data = await res.json();
    
    if (data.success) {
      document.getElementById('loadedFilename').textContent = data.filename;
      updateState(data);
      enableWorkspace();
      showToast('Loaded mock dirty dataset. Try cleaning duplicates and nulls!', 'success');
    } else {
      showToast(data.error || 'Failed to load demo data.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Failed to connect to backend server.', 'error');
  } finally {
    hideLoading();
  }
}

// STATE UPDATE DISPATCHER
function updateState(data) {
  columnTypes = data.column_types || {};
  columnsList = data.summary ? Object.keys(data.profile) : [];
  
  // Update Dashboard
  updateDashboardMetrics(data.summary, data.alerts, data.profile);
  
  // Populate dropdowns & lists
  populateColumnDropdowns();
  
  // Refresh Grid
  gridPage = 1;
  fetchGrid();
  
  // Update Recipe History
  updateHistoryTimeline(data.history, data.history_index);
}

// DASHBOARD RENDERER
function updateDashboardMetrics(summary, alerts, profile) {
  if (!summary) return;

  // 1. Counters
  document.getElementById('lblTotalRows').textContent = summary.rows.toLocaleString();
  document.getElementById('lblTotalCols').textContent = summary.columns.toLocaleString();
  document.getElementById('lblTotalAlerts').textContent = alerts.length.toLocaleString();
  
  // 2. Radial Quality Score
  const score = summary.quality_score;
  document.getElementById('lblQualityScore').textContent = `${score}%`;
  document.getElementById('lblQualityScoreText').textContent = `${score}%`;
  
  const circle = document.querySelector('#qualityScoreCircle .progress');
  const circumference = 2 * Math.PI * 26; // r=26 -> 163.3
  const offset = circumference - (score / 100) * circumference;
  circle.style.strokeDashoffset = offset;
  
  // Adjust circle class for color coding
  const circleContainer = document.getElementById('qualityScoreCircle');
  circleContainer.className = 'quality-score-radial';
  if (score < 50) circleContainer.classList.add('danger');
  else if (score < 80) circleContainer.classList.add('warning');
  
  // 3. Alerts
  const alertsList = document.getElementById('alertsList');
  alertsList.innerHTML = '';
  
  if (alerts.length === 0) {
    alertsList.innerHTML = `
      <div style="text-align: center; color: var(--text-muted); padding: 40px 0;">
        <i data-lucide="check-circle2" style="width: 40px; height: 40px; color: var(--color-success); margin-bottom: 8px;"></i>
        <p>No anomalies detected. Data quality is optimal!</p>
      </div>
    `;
  } else {
    alerts.forEach(alert => {
      const item = document.createElement('div');
      item.className = `alert-item ${alert.type}`;
      
      let icon = 'alert-triangle';
      if (alert.category === 'Duplicates') icon = 'copy-slash';
      else if (alert.category === 'Missing Values') icon = 'shield-question';
      else if (alert.category === 'Formatting') icon = 'case-sensitive';
      else if (alert.category === 'Outliers') icon = 'scissors';
      
      item.innerHTML = `
        <div class="alert-content">
          <i data-lucide="${icon}" class="alert-icon"></i>
          <div class="alert-text">
            <div class="alert-title">${alert.category}</div>
            <div class="alert-desc">${alert.message}</div>
          </div>
        </div>
        <span class="alert-badge ${alert.impact.toLowerCase()}">${alert.impact}</span>
      `;
      alertsList.appendChild(item);
    });
  }
  
  // 4. Column Profiles
  const profileGrid = document.getElementById('profileGrid');
  profileGrid.innerHTML = '';
  
  Object.keys(profile).forEach(colName => {
    const col = profile[colName];
    const card = document.createElement('div');
    card.className = 'col-profile-card';
    
    // Create Stats blocks
    let statsContent = '';
    if (col.type === 'number' && col.stats && col.stats.mean !== undefined) {
      statsContent = `
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val">${col.stats.min !== null ? col.stats.min.toLocaleString(undefined, {maximumFractionDigits:2}) : 'N/A'}</span>
          <span>Min</span>
        </div>
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val">${col.stats.max !== null ? col.stats.max.toLocaleString(undefined, {maximumFractionDigits:2}) : 'N/A'}</span>
          <span>Max</span>
        </div>
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val">${col.stats.mean !== null ? col.stats.mean.toLocaleString(undefined, {maximumFractionDigits:2}) : 'N/A'}</span>
          <span>Mean</span>
        </div>
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val">${col.stats.median !== null ? col.stats.median.toLocaleString(undefined, {maximumFractionDigits:2}) : 'N/A'}</span>
          <span>Median</span>
        </div>
      `;
    } else if (col.type === 'date' && col.stats && col.stats.min) {
      statsContent = `
        <div class="col-profile-stat-item" style="grid-column: span 2">
          <span class="col-profile-stat-val" style="font-size: 11.5px;">${col.stats.min.split(' ')[0]}</span>
          <span>Start Date</span>
        </div>
        <div class="col-profile-stat-item" style="grid-column: span 2">
          <span class="col-profile-stat-val" style="font-size: 11.5px;">${col.stats.max.split(' ')[0]}</span>
          <span>End Date</span>
        </div>
      `;
    } else if (col.stats && col.stats.top_values) {
      // Frequency graph representation
      let freqItems = '';
      const totalNonValues = summary.rows - col.null_count;
      
      col.stats.top_values.forEach(top => {
        const pct = totalNonValues > 0 ? (top.count / totalNonValues) * 100 : 0;
        freqItems += `
          <div class="freq-item">
            <span style="max-width: 110px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;" title="${top.value}">${top.value || '(blank)'}</span>
            <div class="freq-bar-wrapper">
              <div class="freq-bar" style="width: ${pct}%"></div>
            </div>
            <span>${top.count} (${pct.toFixed(0)}%)</span>
          </div>
        `;
      });
      
      statsContent = `
        <div class="col-profile-freq">
          <span style="font-size: 11px; font-weight: 700; color: var(--text-muted);">TOP OCCURRENCES</span>
          ${freqItems || '<p style="font-size: 12px; color: var(--text-muted); margin-top: 4px;">All unique / empty</p>'}
        </div>
      `;
    }

    card.innerHTML = `
      <div class="col-profile-header">
        <span class="col-profile-name" title="${col.name}">${col.name}</span>
        <span class="col-profile-type ${col.type}">${col.type}</span>
      </div>
      <div class="col-profile-stats">
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val" style="color: ${col.null_count > 0 ? 'var(--color-warning)' : 'inherit'};">${col.null_count} (${col.null_pct}%)</span>
          <span>Nulls</span>
        </div>
        <div class="col-profile-stat-item">
          <span class="col-profile-stat-val">${col.unique_count} (${col.unique_pct}%)</span>
          <span>Unique</span>
        </div>
        ${statsContent}
      </div>
    `;
    profileGrid.appendChild(card);
  });
  
  lucide.createIcons();
}

// DROPDOWNS POPULATION
function populateColumnDropdowns() {
  const allDropdowns = document.querySelectorAll('.select-columns-list');
  const numericDropdowns = document.querySelectorAll('.select-numeric-columns-list');
  
  // Separate list for numeric columns
  const numericCols = columnsList.filter(col => columnTypes[col] === 'number');

  // Fill standard column selections
  allDropdowns.forEach(select => {
    // Keep initial optional items if they exist
    const initialVal = select.value;
    const hasEmptyOption = select.querySelector('option[value=""]') !== null;
    
    select.innerHTML = '';
    if (hasEmptyOption) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = select.id === 'chartColY' ? '-- Count Rows (No Y Column) --' : '-- Choose Column --';
      select.appendChild(option);
    }
    
    columnsList.forEach(col => {
      const option = document.createElement('option');
      option.value = col;
      option.textContent = col;
      select.appendChild(option);
    });
    
    select.value = initialVal && columnsList.includes(initialVal) ? initialVal : select.firstElementChild?.value || '';
  });

  // Fill numeric columns selections
  numericDropdowns.forEach(select => {
    const initialVal = select.value;
    select.innerHTML = '';
    
    if (numericCols.length === 0) {
      const option = document.createElement('option');
      option.value = '';
      option.textContent = '-- No Numeric Columns --';
      select.appendChild(option);
      return;
    }
    
    numericCols.forEach(col => {
      const option = document.createElement('option');
      option.value = col;
      option.textContent = col;
      select.appendChild(option);
    });
    
    select.value = initialVal && numericCols.includes(initialVal) ? initialVal : select.firstElementChild.value || '';
  });
  
  // Render duplicate columns checklist
  const dupChecklist = document.getElementById('dupColumnsGroup');
  dupChecklist.innerHTML = '';
  columnsList.forEach(col => {
    const label = document.createElement('label');
    label.className = 'checkbox-item';
    label.innerHTML = `
      <input type="checkbox" name="dupCheckCols" value="${col}">
      <span>${col}</span>
    `;
    dupChecklist.appendChild(label);
  });
}

// INTERACTIVE GRID CONTROLLER
function initGridControls() {
  const searchInput = document.getElementById('gridSearch');
  const limitSelect = document.getElementById('gridLimit');
  const prevBtn = document.getElementById('btnPagePrev');
  const nextBtn = document.getElementById('btnPageNext');
  
  // Debounced search
  let searchTimeout = null;
  searchInput.addEventListener('input', () => {
    clearTimeout(searchTimeout);
    searchTimeout = setTimeout(() => {
      gridSearch = searchInput.value;
      gridPage = 1;
      fetchGrid();
    }, 450);
  });
  
  limitSelect.addEventListener('change', () => {
    gridPerPage = parseInt(limitSelect.value);
    gridPage = 1;
    fetchGrid();
  });
  
  prevBtn.addEventListener('click', () => {
    if (gridPage > 1) {
      gridPage--;
      fetchGrid();
    }
  });
  
  nextBtn.addEventListener('click', () => {
    gridPage++;
    fetchGrid();
  });
}

// Fetch grid page from Flask API
async function fetchGrid() {
  if (!datasetLoaded) return;
  
  try {
    const res = await fetch('/api/grid', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        page: gridPage,
        per_page: gridPerPage,
        search: gridSearch,
        sort_column: gridSortCol,
        sort_direction: gridSortDir
      })
    });
    const data = await res.json();
    
    if (data.success) {
      renderGridTable(data);
    } else {
      showToast(data.error || 'Failed to fetch grid data.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Failed to load table grid page.', 'error');
  }
}

// Render parsed grid array to browser table DOM
function renderGridTable(data) {
  const headerTr = document.getElementById('tableHeader');
  const bodyTbody = document.getElementById('tableBody');
  
  // Clear
  headerTr.innerHTML = '';
  bodyTbody.innerHTML = '';
  
  // Headers
  data.columns.forEach(col => {
    const th = document.createElement('th');
    const type = columnTypes[col] || 'string';
    
    let sortIndicator = '';
    if (gridSortCol === col) {
      sortIndicator = gridSortDir === 'asc' ? ' ▴' : ' ▾';
    }
    
    th.innerHTML = `
      <div class="th-content">
        <span>${col}${sortIndicator}</span>
        <span class="type-badge">${type}</span>
      </div>
    `;
    
    th.addEventListener('click', () => {
      if (gridSortCol === col) {
        gridSortDir = gridSortDir === 'asc' ? 'desc' : 'asc';
      } else {
        gridSortCol = col;
        gridSortDir = 'asc';
      }
      fetchGrid();
    });
    
    headerTr.appendChild(th);
  });
  
  // Rows
  if (data.rows.length === 0) {
    const tr = document.createElement('tr');
    tr.innerHTML = `<td colspan="${data.columns.length}" style="text-align: center; color: var(--text-muted); padding: 40px 0;">No matching entries found.</td>`;
    bodyTbody.appendChild(tr);
  } else {
    data.rows.forEach(row => {
      const tr = document.createElement('tr');
      data.columns.forEach(col => {
        const td = document.createElement('td');
        const val = row[col];
        const type = columnTypes[col] || 'string';
        
        if (val === null || val === undefined) {
          td.textContent = 'NaN';
          td.className = 'null-value';
        } else {
          td.textContent = val;
          if (type === 'number') td.className = 'number-value';
          else if (type === 'date') td.className = 'date-value';
        }
        tr.appendChild(td);
      });
      bodyTbody.appendChild(tr);
    });
  }
  
  // Pagination details
  const startRow = data.total_rows === 0 ? 0 : (data.page - 1) * data.per_page + 1;
  const endRow = Math.min(data.page * data.per_page, data.total_rows);
  document.getElementById('gridPageInfo').textContent = `Showing ${startRow} to ${endRow} of ${data.total_rows.toLocaleString()} rows`;
  document.getElementById('lblPageNumber').textContent = `Page ${data.page}`;
  
  // Disable toggle
  document.getElementById('btnPagePrev').disabled = (data.page <= 1);
  document.getElementById('btnPageNext').disabled = (endRow >= data.total_rows);
}

// CLEANING TOOLS PANEL TRIGGER ACTIONS
function initCleaningOperations() {
  const sidebarBtns = document.querySelectorAll('.cleaning-op-btn');
  const opBlocks = document.querySelectorAll('.op-config-block');
  
  sidebarBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      sidebarBtns.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      
      const opId = btn.getAttribute('data-op');
      opBlocks.forEach(block => {
        block.style.display = block.id === opId ? 'block' : 'none';
      });
    });
  });
  
  // Missing values strategy specific input toggle
  const nullMethod = document.getElementById('nullMethod');
  nullMethod.addEventListener('change', () => {
    const isConstant = nullMethod.value === 'fill_constant';
    document.getElementById('nullConstantGroup').style.display = isConstant ? 'block' : 'none';
  });

  // Derived column operand B toggle
  const operandBRadios = document.getElementsByName('operandBType');
  operandBRadios.forEach(radio => {
    radio.addEventListener('change', () => {
      const isCol = document.querySelector('input[name="operandBType"]:checked').value === 'column';
      document.getElementById('derivedColB').style.display = isCol ? 'block' : 'none';
      document.getElementById('derivedConstantVal').style.display = isCol ? 'none' : 'block';
    });
  });

  // Run Cleaning Action
  document.getElementById('btnApplyCleaning').addEventListener('click', runSelectedCleanOperation);
}

// Gathers active inputs and posts to /api/clean
async function runSelectedCleanOperation() {
  const activeOpBtn = document.querySelector('.cleaning-op-btn.active');
  if (!activeOpBtn) return;
  
  const opId = activeOpBtn.getAttribute('data-op');
  let payload = {};
  
  // 1. DUPLICATES
  if (opId === 'dupOp') {
    payload.action = 'remove_duplicates';
    const checkedBoxes = document.querySelectorAll('input[name="dupCheckCols"]:checked');
    payload.columns = Array.from(checkedBoxes).map(cb => cb.value);
  }
  // 2. MISSING VALUES
  else if (opId === 'nullOp') {
    payload.action = 'handle_missing';
    payload.column = document.getElementById('nullTargetCol').value;
    payload.method = document.getElementById('nullMethod').value;
    payload.value = document.getElementById('nullConstantVal').value;
  }
  // 3. OUTLIER TREATMENT
  else if (opId === 'outlierOp') {
    payload.action = 'handle_outliers';
    payload.column = document.getElementById('outlierTargetCol').value;
    payload.method = document.getElementById('outlierMethod').value;
  }
  // 4. RENAME COLUMN
  else if (opId === 'renameOp') {
    payload.action = 'rename_column';
    payload.column = document.getElementById('renameTargetCol').value;
    payload.new_name = document.getElementById('renameNewName').value.trim();
    if (!payload.new_name) {
      showToast('New column name cannot be blank.', 'error');
      return;
    }
  }
  // 5. CHANGE TYPE
  else if (opId === 'typeOp') {
    payload.action = 'change_type';
    payload.column = document.getElementById('typeTargetCol').value;
    payload.type = document.getElementById('typeTargetType').value;
  }
  // 6. DERIVED COLUMN
  else if (opId === 'derivedOp') {
    payload.action = 'derived_column';
    payload.new_column_name = document.getElementById('derivedNewName').value.trim();
    payload.colA = document.getElementById('derivedColA').value;
    payload.operator = document.getElementById('derivedOperator').value;
    payload.operand_type = document.querySelector('input[name="operandBType"]:checked').value;
    payload.colB = document.getElementById('derivedColB').value;
    payload.constant_value = document.getElementById('derivedConstantVal').value;
    
    if (!payload.new_column_name) {
      showToast('Please specify a name for the calculated column.', 'error');
      return;
    }
  }
  // 7. DROP COLUMN
  else if (opId === 'dropOp') {
    payload.action = 'drop_column';
    payload.column = document.getElementById('dropTargetCol').value;
  }
  // 8. STANDARDIZE TEXT
  else if (opId === 'textOp') {
    payload.action = 'standardize_text';
    payload.column = document.getElementById('textTargetCol').value;
    payload.method = document.getElementById('textMethod').value;
  }
  // 9. FIND AND REPLACE
  else if (opId === 'replaceOp') {
    payload.action = 'find_replace';
    payload.column = document.getElementById('replaceTargetCol').value;
    payload.find_value = document.getElementById('replaceFindVal').value;
    payload.replace_value = document.getElementById('replaceReplaceVal').value;
    payload.match_mode = document.getElementById('replaceMatchMode').value;
  }
  
  showLoading('Executing data cleaning algorithm...');
  
  try {
    const res = await fetch('/api/clean', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    
    if (data.success) {
      updateState(data);
      showToast(data.log || 'Operation applied successfully!', 'success');
      
      // Navigate to grid panel to inspect changes
      document.getElementById('navGrid').click();
    } else {
      showToast(data.error || 'Operation failed.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Failed to apply cleaning instruction.', 'error');
  } finally {
    hideLoading();
  }
}

// HISTORY ACTIONS (UNDO/REDO)
async function undoLastOperation() {
  showLoading('Undoing last operation...');
  try {
    const res = await fetch('/api/undo', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      updateState(data);
      showToast(data.log || 'Undone last change.', 'info');
    } else {
      showToast(data.error || 'Nothing to undo.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Network error while undoing.', 'error');
  } finally {
    hideLoading();
  }
}

async function redoLastOperation() {
  showLoading('Redoing operation...');
  try {
    const res = await fetch('/api/redo', { method: 'POST' });
    const data = await res.json();
    if (data.success) {
      updateState(data);
      showToast(data.log || 'Redone change.', 'info');
    } else {
      showToast(data.error || 'Nothing to redo.', 'error');
    }
  } catch (err) {
    console.error(err);
    showToast('Network error while redoing.', 'error');
  } finally {
    hideLoading();
  }
}

// UPDATE RECIPE LOG TIMELINE
function updateHistoryTimeline(history, activeIndex) {
  const timeline = document.getElementById('historyTimeline');
  timeline.innerHTML = '';
  
  const btnUndo = document.getElementById('btnUndo');
  const btnRedo = document.getElementById('btnRedo');
  const btnTimeUndo = document.getElementById('btnTimelineUndo');
  const btnTimeRedo = document.getElementById('btnTimelineRedo');
  
  // Set history navigation button states
  const canUndo = activeIndex > 0;
  const canRedo = activeIndex < history.length - 1;
  
  btnUndo.disabled = !canUndo;
  btnTimeUndo.disabled = !canUndo;
  btnRedo.disabled = !canRedo;
  btnTimeRedo.disabled = !canRedo;

  history.forEach((step, idx) => {
    const item = document.createElement('div');
    
    let statusClass = 'future';
    if (idx === activeIndex) statusClass = 'active';
    else if (idx < activeIndex) statusClass = 'completed'; // wait, style supports "timeline-item" class + "future" or "active" (active has blue bullet, else normal grey. If idx < activeIndex, we can keep normal active indicator but no glowing border).
    
    // We add appropriate CSS classes
    item.className = 'timeline-item';
    if (idx === activeIndex) item.classList.add('active');
    else if (idx > activeIndex) item.classList.add('future');
    
    item.innerHTML = `
      <div class="timeline-content">
        <div class="timeline-action">${step}</div>
        <div class="timeline-index">${idx === 0 ? 'Original Dataset' : `Step ${idx}`}</div>
      </div>
    `;
    timeline.appendChild(item);
  });
}

// EXPORT DOWNLOADS
function exportData(format) {
  if (!datasetLoaded) return;
  showToast(`Compiling ${format.toUpperCase()} export...`, 'info');
  window.location.href = `/api/export?format=${format}`;
}
