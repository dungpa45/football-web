let echartsScriptPromise;

function loadPlayerStatsECharts() {
    if (typeof echarts !== 'undefined') {
        return Promise.resolve();
    }
    if (!echartsScriptPromise) {
        echartsScriptPromise = new Promise((resolve, reject) => {
            const script = document.createElement('script');
            script.src = 'https://cdn.jsdelivr.net/npm/echarts@5.6.0/dist/echarts.min.js';
            script.onload = resolve;
            script.onerror = () => {
                echartsScriptPromise = null;
                reject(new Error('The chart library could not be loaded.'));
            };
            document.head.append(script);
        });
    }
    return echartsScriptPromise;
}

function initializePlayerScatterChart(config) {
    const details = document.getElementById(config.detailsId);
    const chartElement = details.querySelector('.team-stat-scatter');
    const status = details.querySelector(config.statusSelector);
    const minMinutesInput = document.getElementById(config.minMinutesId);
    const positionFilter = document.getElementById(config.positionFilterId);
    const positionInputs = positionFilter.querySelectorAll('input[type="checkbox"]');
    let chart;
    let resizeObserver;
    let rows;
    let loading = false;

    async function fetchRows() {
        const response = await fetch(details.dataset.url);
        if (!response.ok) {
            const result = await response.json().catch(() => ({}));
            throw new Error(result.error || config.fetchError);
        }
        const result = await response.json();
        if (!Array.isArray(result.rows)) {
            throw new Error(config.invalidDataError);
        }
        return result.rows;
    }

    function renderChart() {
        const minMinutes = Number(minMinutesInput.value);
        const selectedPositions = Array.from(positionInputs)
            .filter(input => input.checked)
            .map(input => input.value);
        const allPositionsSelected = selectedPositions.length === positionInputs.length;
        const data = rows
            .filter(player =>
                Number.isFinite(player.minutes) &&
                player.minutes >= minMinutes &&
                (allPositionsSelected ||
                    selectedPositions.includes(player.position)) &&
                config.filter(player)
            )
            .map(player => [
                player[config.xField],
                player[config.yField],
                player.player_name,
                player.player_id,
                player.team_names,
                player.minutes
            ]);

        if (!data.length) {
            status.hidden = false;
            status.textContent = 'No players meet the selected filters.';
            if (chart) {
                chart.clear();
            }
            return;
        }

        status.hidden = true;
        chart.setOption({
            animationDuration: 300,
            grid: { top: 24, right: 24, bottom: 58, left: 76, containLabel: true },
            tooltip: {
                trigger: 'item',
                formatter: params => {
                    const [xValue, yValue, name, , teams, minutes] = params.value;
                    const playerName = echarts.format.encodeHTML(String(name));
                    const team = teams
                        ? `<br/>${echarts.format.encodeHTML(String(teams))}`
                        : '';
                    return `${playerName}${team}` +
                        `<br/>${config.xLabel}: ${xValue.toLocaleString()}` +
                        `<br/>${config.yLabel}: ${yValue.toLocaleString()}` +
                        `<br/>Minutes: ${minutes.toLocaleString()}`;
                }
            },
            xAxis: {
                type: 'value',
                name: config.xLabel,
                nameLocation: 'middle',
                nameGap: 34,
                nameTextStyle: { color: '#b8b7cc' },
                axisLabel: { color: '#b8b7cc' },
                axisLine: { lineStyle: { color: 'rgba(255,255,255,0.2)' } },
                splitLine: { lineStyle: { color: 'rgba(255,255,255,0.07)' } }
            },
            yAxis: {
                type: 'value',
                name: config.yLabel,
                nameLocation: 'middle',
                nameGap: 58,
                nameTextStyle: { color: '#b8b7cc' },
                axisLabel: { color: '#b8b7cc' },
                axisLine: { lineStyle: { color: 'rgba(255,255,255,0.2)' } },
                splitLine: { lineStyle: { color: 'rgba(255,255,255,0.07)' } }
            },
            series: [{
                type: 'scatter',
                data,
                symbol: value =>
                    `image:///media/player/${value[3]}.png`,
                symbolSize: 28,
                emphasis: { scale: 1.5 }
            }]
        }, true);
    }

    async function loadChart() {
        if (rows || loading) {
            if (rows) {
                renderChart();
            }
            return;
        }
        loading = true;
        status.hidden = false;
        status.textContent = config.loadingMessage;
        try {
            await loadPlayerStatsECharts();
            rows = await fetchRows();
            chart = echarts.init(chartElement);
            renderChart();
            resizeObserver = new ResizeObserver(() => chart.resize());
            resizeObserver.observe(chartElement);
        } catch (error) {
            status.textContent = error.message || config.fetchError;
        } finally {
            loading = false;
        }
    }

    details.addEventListener('toggle', () => {
        if (!details.open) {
            return;
        }
        if (chart) {
            chart.resize();
        }
        loadChart();
    });

    minMinutesInput.addEventListener('input', () => {
        const value = Number(minMinutesInput.value);
        if (!Number.isInteger(value) || value < 0) {
            minMinutesInput.setCustomValidity('Enter a non-negative whole number.');
            return;
        }
        minMinutesInput.setCustomValidity('');
        details.dataset.minMinutes = String(value);
        if (rows) {
            renderChart();
        }
    });

    positionInputs.forEach(input => {
        input.addEventListener('change', () => {
            if (rows) {
                renderChart();
            }
        });
    });
}

initializePlayerScatterChart({
    detailsId: 'player-stat-scatter-details',
    statusSelector: '.player-stat-chart-status',
    minMinutesId: 'player-stat-min-minutes',
    positionFilterId: 'player-stat-position-filter',
    xField: 'total_att_assist',
    yField: 'won_contest',
    xLabel: 'Total chances created',
    yLabel: 'Successful dribbles per 90',
    loadingMessage: 'Loading player statistics…',
    fetchError: 'Could not load player statistics.',
    invalidDataError: 'FotMob returned invalid player statistics.',
    filter: player =>
        Number.isFinite(player.total_att_assist) && player.total_att_assist > 5 ||
        Number.isFinite(player.won_contest) && player.won_contest > 1
});

initializePlayerScatterChart({
    detailsId: 'player-long-balls-scatter-details',
    statusSelector: '.player-long-balls-chart-status',
    minMinutesId: 'player-long-balls-min-minutes',
    positionFilterId: 'player-long-balls-position-filter',
    xField: 'lbp_total',
    yField: 'accurate_long_balls',
    xLabel: 'Line-breaking passes',
    yLabel: 'Accurate long balls',
    loadingMessage: 'Loading player long-ball statistics…',
    fetchError: 'Could not load player long-ball statistics.',
    invalidDataError: 'FotMob returned invalid player long-ball statistics.',
    filter: player =>
        Number.isFinite(player.lbp_total) &&
        Number.isFinite(player.accurate_long_balls) &&
        (player.lbp_total >= 5 || player.accurate_long_balls >= 2)
});

initializePlayerScatterChart({
    detailsId: 'player-shooting-scatter-details',
    statusSelector: '.player-shooting-chart-status',
    minMinutesId: 'player-shooting-min-minutes',
    positionFilterId: 'player-shooting-position-filter',
    xField: 'expected_goalsontarget',
    yField: 'total_scoring_att',
    xLabel: 'Expected goals on target (xGOT)',
    yLabel: 'Shots per 90',
    loadingMessage: 'Loading player shooting statistics…',
    fetchError: 'Could not load player shooting statistics.',
    invalidDataError: 'FotMob returned invalid player shooting statistics.',
    filter: player =>
        Number.isFinite(player.expected_goalsontarget) &&
        Number.isFinite(player.total_scoring_att) &&
        player.expected_goalsontarget >= 0.2 &&
        player.total_scoring_att >= 0.1 &&
        (player.expected_goalsontarget >= 1 || player.total_scoring_att >= 1)
});

initializePlayerScatterChart({
    detailsId: 'player-clearances-scatter-details',
    statusSelector: '.player-clearances-chart-status',
    minMinutesId: 'player-clearances-min-minutes',
    positionFilterId: 'player-clearances-position-filter',
    xField: 'effective_clearance',
    yField: 'outfielder_block',
    xLabel: 'Clearances',
    yLabel: 'Blocks',
    loadingMessage: 'Loading player clearance statistics…',
    fetchError: 'Could not load player clearance statistics.',
    invalidDataError: 'FotMob returned invalid player clearance statistics.',
    filter: player =>
        Number.isFinite(player.effective_clearance) &&
        Number.isFinite(player.outfielder_block) &&
        // player.effective_clearance >= 5 &&
        // player.outfielder_block >= 2 &&
        (player.effective_clearance >= 1.5 || player.outfielder_block >= 0.3)
});
