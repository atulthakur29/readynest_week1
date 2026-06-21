// Visualizer Controller using Chart.js

let activeChart = null;

const CHART_THEME_COLORS = {
  primary: '#6366f1',
  secondary: '#8b5cf6',
  accent: '#f43f5e',
  success: '#10b981',
  warning: '#f59e0b',
  info: '#0ea5e9',
  border: 'rgba(255, 255, 255, 0.08)',
  text: '#94a3b8',
  grid: 'rgba(255, 255, 255, 0.04)',
  palette: [
    '#6366f1', '#8b5cf6', '#0ea5e9', '#10b981', '#f59e0b',
    '#f43f5e', '#3b82f6', '#ec4899', '#14b8a6', '#f97316'
  ]
};

// Set default global styles for Chart.js
if (typeof Chart !== 'undefined') {
  Chart.defaults.color = CHART_THEME_COLORS.text;
  Chart.defaults.borderColor = CHART_THEME_COLORS.border;
  Chart.defaults.font.family = "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif";
}

function initVisualizerUI() {
  const chartTypeSelect = document.getElementById('chartTypeSelect');
  const chartColYGroup = document.getElementById('chartColYGroup');
  const chartAggGroup = document.getElementById('chartAggGroup');
  
  // Toggle input fields based on chart selection
  chartTypeSelect.addEventListener('change', () => {
    const type = chartTypeSelect.value;
    
    if (type === 'histogram') {
      chartColYGroup.style.display = 'none';
      chartAggGroup.style.display = 'none';
      document.getElementById('lblChartColX').textContent = 'Target Column:';
    } else if (type === 'scatter') {
      chartColYGroup.style.display = 'block';
      chartAggGroup.style.display = 'none';
      document.getElementById('lblChartColX').textContent = 'X-Axis Column (Numeric):';
      document.querySelector('#chartColYGroup label').textContent = 'Y-Axis Column (Numeric):';
      
      // Update Y options to remove 'Count Rows' option
      const chartColY = document.getElementById('chartColY');
      if (chartColY.options[0] && chartColY.options[0].value === '') {
        chartColY.remove(0);
      }
    } else {
      chartColYGroup.style.display = 'block';
      chartAggGroup.style.display = 'block';
      document.getElementById('lblChartColX').textContent = 'X-Axis Column:';
      document.querySelector('#chartColYGroup label').textContent = 'Y-Axis Column:';
      
      // Add back 'Count Rows' option if missing
      const chartColY = document.getElementById('chartColY');
      if (chartColY.options[0] && chartColY.options[0].value !== '') {
        const option = document.createElement('option');
        option.value = '';
        option.textContent = '-- Count Rows (No Y Column) --';
        chartColY.insertBefore(option, chartColY.firstChild);
        chartColY.value = '';
      }
    }
  });

  document.getElementById('btnRenderChart').addEventListener('click', renderChartData);
  document.getElementById('btnDownloadChart').addEventListener('click', downloadChartImage);
}

// Fetch aggregated chart data from backend and plot it
async function renderChartData() {
  const chartType = document.getElementById('chartTypeSelect').value;
  const colX = document.getElementById('chartColX').value;
  const colY = document.getElementById('chartColY').value;
  const agg = document.getElementById('chartAgg').value;

  if (!colX) {
    showToast('Please select at least the X-axis column.', 'error');
    return;
  }

  showLoading('Compiling graph coordinates...');

  try {
    const res = await fetch('/api/chart-data', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ chart_type: chartType, col_x: colX, col_y: colY, agg: agg })
    });
    const data = await res.json();
    
    if (!data.success) {
      showToast(data.error || 'Failed to render chart data.', 'error');
      hideLoading();
      return;
    }

    plotChart(chartType, data);
    showToast('Graph generated successfully!', 'success');
  } catch (err) {
    console.error(err);
    showToast('Failed to connect to backend aggregation server.', 'error');
  } finally {
    hideLoading();
  }
}

// Draw the graph on canvas
function plotChart(type, data) {
  const canvas = document.getElementById('chartCanvas');
  const placeholder = document.getElementById('chartPlaceholder');
  const downloadBtn = document.getElementById('btnDownloadChart');
  
  placeholder.style.display = 'none';
  canvas.style.display = 'block';
  downloadBtn.style.display = 'block';

  if (activeChart) {
    activeChart.destroy();
  }

  const ctx = canvas.getContext('2d');
  
  let chartConfig = {
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: type !== 'scatter' && type !== 'histogram',
          position: 'top',
          labels: {
            boxWidth: 12,
            font: { weight: 500 }
          }
        },
        tooltip: {
          backgroundColor: '#1e293b',
          titleColor: '#ffffff',
          bodyColor: '#94a3b8',
          borderColor: 'rgba(255,255,255,0.08)',
          borderWidth: 1,
          padding: 10,
          displayColors: true,
          boxPadding: 4
        }
      },
      scales: {
        x: {
          grid: { color: CHART_THEME_COLORS.grid },
          ticks: { color: CHART_THEME_COLORS.text },
          title: {
            display: true,
            text: data.col_x,
            color: '#f8fafc',
            font: { size: 13, weight: 600 }
          }
        },
        y: {
          grid: { color: CHART_THEME_COLORS.grid },
          ticks: { color: CHART_THEME_COLORS.text },
          title: {
            display: true,
            text: data.col_y || 'Frequency Count',
            color: '#f8fafc',
            font: { size: 13, weight: 600 }
          }
        }
      }
    }
  };

  // Adjust config by chart type
  if (type === 'histogram') {
    chartConfig.type = 'bar';
    chartConfig.data = {
      labels: data.labels,
      datasets: [{
        label: `Frequency of ${data.col_x}`,
        data: data.values,
        backgroundColor: 'rgba(99, 102, 241, 0.45)',
        borderColor: CHART_THEME_COLORS.primary,
        borderWidth: 1.5,
        barPercentage: 1.0,
        categoryPercentage: 1.0
      }]
    };
    chartConfig.options.scales.x.grid.display = false;
    
  } else if (type === 'scatter') {
    chartConfig.type = 'scatter';
    chartConfig.data = {
      datasets: [{
        label: `${data.col_y} vs ${data.col_x}`,
        data: data.points,
        backgroundColor: 'rgba(139, 92, 246, 0.5)',
        borderColor: CHART_THEME_COLORS.secondary,
        borderWidth: 1,
        pointRadius: 5,
        pointHoverRadius: 7
      }]
    };
    
  } else if (type === 'pie') {
    chartConfig.type = 'doughnut'; // Doughnut looks more premium than standard pie
    chartConfig.data = {
      labels: data.labels,
      datasets: [{
        data: data.values,
        backgroundColor: CHART_THEME_COLORS.palette.slice(0, data.labels.length),
        borderWidth: 2,
        borderColor: '#121824' // Matching background
      }]
    };
    // Pie charts don't use scales
    chartConfig.options.scales = {
      x: { display: false },
      y: { display: false }
    };
    chartConfig.options.cutout = '65%';
    
  } else if (type === 'line') {
    chartConfig.type = 'line';
    chartConfig.data = {
      labels: data.labels,
      datasets: [{
        label: data.col_y || 'Count',
        data: data.values,
        borderColor: CHART_THEME_COLORS.primary,
        backgroundColor: 'rgba(99, 102, 241, 0.08)',
        fill: true,
        tension: 0.3,
        borderWidth: 2,
        pointRadius: 3,
        pointHoverRadius: 6
      }]
    };
    
  } else {
    // BAR CHART
    chartConfig.type = 'bar';
    
    // Check if there are many labels, if so we color them single, otherwise map palette
    const bgColors = data.labels.length > 8 
      ? 'rgba(99, 102, 241, 0.65)' 
      : CHART_THEME_COLORS.palette.slice(0, data.labels.length);
      
    chartConfig.data = {
      labels: data.labels,
      datasets: [{
        label: data.col_y || 'Count',
        data: data.values,
        backgroundColor: bgColors,
        borderRadius: 4,
        borderWidth: 0
      }]
    };
  }

  activeChart = new Chart(ctx, chartConfig);
}

// Download chart as PNG
function downloadChartImage() {
  const canvas = document.getElementById('chartCanvas');
  if (!canvas || canvas.style.display === 'none') return;
  
  const link = document.createElement('a');
  link.download = `AeroClean_chart_${Date.now()}.png`;
  link.href = canvas.toDataURL('image/png');
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  showToast('Chart downloaded as PNG image.', 'success');
}
