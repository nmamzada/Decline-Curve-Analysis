import base64
import io
import pandas as pd
import numpy as np
from scipy.optimize import curve_fit

# Arps decline functions
def arps_exponential(t, qi, di):
    return qi * np.exp(-di * t)

def arps_harmonic(t, qi, di):
    return qi / (1 + di * t)

def arps_hyperbolic(t, qi, di, b):
    return qi / (1 + b * di * t)**(1 / b)

# Dash imports
import dash
from dash import dcc, html, Input, Output, State
import dash_table
import plotly.graph_objects as go

# Initialize app
app = dash.Dash(__name__)
server = app.server

# Layout
dashboard = html.Div([
    html.H2("📉 Decline Curve Analysis Dashboard (Dash)"),
    # File upload
    html.Div([
        dcc.Upload(
            id='upload-data',
            children=html.Div(['Drag & drop or click to select a file (CSV or Excel)']),
            style={
                'width': '100%', 'height': '50px', 'lineHeight': '50px',
                'borderWidth': '1px', 'borderStyle': 'dashed', 'borderRadius': '5px',
                'textAlign': 'center', 'marginBottom': '10px'
            }, multiple=False
        ),
        html.Div(id='output-data-upload', style={'color': 'green'})
    ], style={'width': '35%', 'display': 'inline-block', 'verticalAlign': 'top'}),

    # Action buttons including Undo
    html.Div([
        html.Button('Refit & Forecast', id='refit-button', n_clicks=0),
        html.Button('Delete Selected', id='delete-button', n_clicks=0),
        html.Button('Undo', id='undo-button', n_clicks=0)
    ], style={'width': '30%', 'display': 'inline-block', 'paddingLeft': '20px'}),

    # Data table and parameter table
    html.Div([
        dash_table.DataTable(
            id='data-table',
            columns=[{'name': c, 'id': c} for c in ['Date', 'Rate_bbl_per_day', 'Cumulative_bbl', 'Time']],
            data=[], editable=True, row_deletable=True, page_size=10, style_table={'overflowX': 'auto','maxHeight':'300px'}
        ),
        html.Br(),
        dash_table.DataTable(
            id='param-table',
            columns=[{'name': 'Parameter', 'id': 'param'}, {'name': 'Value', 'id': 'value'}], data=[]
        )
    ], style={'width': '90%', 'padding': '20px'}),

    # Main plots
    html.Div([
        dcc.Graph(id='rate-time-graph', config={'modeBarButtonsToAdd': ['lasso2d']}),
        dcc.Graph(id='rate-cum-graph')
    ], style={'width': '90%', 'display': 'inline-block'}),

    # Custom parameter inputs
    html.Div([
        html.H3('Custom Parameter Plot'),
        html.Div([
            html.Label('qi:'), dcc.Input(id='qi-input', type='number', placeholder='Enter qi', style={'marginRight':'10px'}),
            html.Label('di:'), dcc.Input(id='di-input', type='number', placeholder='Enter di', style={'marginRight':'10px'}),
            html.Label('b:'), dcc.Input(id='b-input', type='number', placeholder='Enter b', style={'marginRight':'10px'}),
            html.Button('Plot Custom', id='custom-button', n_clicks=0)
        ], style={'marginBottom':'10px'}),
        dash_table.DataTable(
            id='custom-param-table',
            columns=[{'name':'Parameter','id':'param'},{'name':'Value','id':'value'}], data=[], style_table={'width':'50%'}
        ),
        dcc.Graph(id='custom-graph')
    ], style={'width': '90%', 'padding':'20px', 'borderTop':'1px solid #ccc'}),

    # Hidden storage for history
    dcc.Store(id='history-store', data=[])
])

app.layout = dashboard

# Helper to parse file

def parse_contents(contents, filename):
    content_type, content_string = contents.split(',')
    decoded = base64.b64decode(content_string)
    try:
        if filename.lower().endswith('.csv'):
            df = pd.read_csv(io.StringIO(decoded.decode('utf-8')))
        else:
            xls = pd.read_excel(io.BytesIO(decoded), sheet_name=None)
            df = pd.concat(xls.values(), ignore_index=True)
        df = df.rename(columns=lambda x: x.strip())
        df['Date'] = pd.to_datetime(df['Date'])
        df = df.sort_values('Date')
        df['Time'] = (df['Date'] - df['Date'].min()).dt.total_seconds()/(3600*24*30)
        return df.to_dict('records')
    except Exception as e:
        print(f"File parse error: {e}")
        return []

# Manage data with history for undo
@app.callback(
    [Output('data-table','data'), Output('output-data-upload','children'), Output('history-store','data')],
    [Input('upload-data','contents'), Input('delete-button','n_clicks'), Input('undo-button','n_clicks'), Input('data-table','data_timestamp')],
    [State('upload-data','filename'), State('data-table','data'), State('rate-time-graph','selectedData'), State('history-store','data')]
)
def handle_data_with_undo(upload_contents, del_clicks, undo_clicks, table_ts, filename, current_data, selectedData, history):
    ctx = dash.callback_context
    if not ctx.triggered:
        return [], '', []
    prop = ctx.triggered[0]['prop_id'].split('.')[0]
    # Upload resets history
    if prop=='upload-data' and upload_contents:
        records = parse_contents(upload_contents, filename)
        msg = f"Loaded {len(records)} rows from {filename}."
        return records, msg, [records]
    # Delete selected: push current state to history
    if prop=='delete-button' and selectedData:
        prev = current_data.copy() if current_data else []
        times = {pt['x'] for pt in selectedData['points']}
        filtered = [r for r in prev if r.get('Time') not in times]
        return filtered, '', history + [prev]
    # Undo: pop last
    if prop=='undo-button' and history:
        last = history[-1]
        new_hist = history[:-1]
        return last, '', new_hist
    # Table edits: update history
    if prop=='data-table':
        return current_data, '', history + [current_data.copy()]
    return dash.no_update, dash.no_update, history

# Refit & forecasting
@app.callback(
    [Output('rate-time-graph','figure'), Output('rate-cum-graph','figure'), Output('param-table','data')],
    Input('refit-button','n_clicks'), State('data-table','data')
)
def update_graphs(n_clicks, records):
    if not records:
        return go.Figure(), go.Figure(), []
    df = pd.DataFrame(records)
    t, q = df['Time'].values, df['Rate_bbl_per_day'].values
    t_fore = np.linspace(0, t.max()+24,200)
    try:
        qi, di, b = curve_fit(arps_hyperbolic, t,q,bounds=(0,[1e6,1,1]))[0]
    except Exception as e:
        err_fig = go.Figure().add_annotation(text=f"Fit error: {e}", xref='paper', yref='paper', showarrow=False)
        return err_fig, err_fig, []
    if abs(b)<0.05:
        fn,label=arps_exponential,'Exponential'; b=0; q_fit=fn(t_fore,qi,di)
    elif abs(b-1)<0.05:
        fn,label=arps_harmonic,'Harmonic'; b=1; q_fit=fn(t_fore,qi,di)
    else:
        fn,label=arps_hyperbolic,f'Hyperbolic (b={b:.2f})'; q_fit=fn(t_fore,qi,di,b)
    fig_rt = go.Figure([
        go.Scatter(x=t,y=q,mode='markers',name='Actual',selected={'marker':{'color':'red'}},unselected={'marker':{'opacity':0.3}}),
        go.Scatter(x=t_fore,y=q_fit,mode='lines',name=label)
    ])
    fig_rt.update_layout(dragmode='lasso',title='Rate vs Time',xaxis_title='Time (months)',yaxis_title='Rate')
    cum_fit = np.cumsum(q_fit)*(t_fore[1]-t_fore[0])
    fig_rc = go.Figure([
        go.Scatter(x=df['Cumulative_bbl'],y=q,mode='markers',name='Actual'),
        go.Scatter(x=cum_fit,y=q_fit,mode='lines',name=label)
    ])
    fig_rc.update_layout(title='Rate vs Cumulative',xaxis_title='Cumulative',yaxis_title='Rate')
    params = [{'param':'qi','value':float(qi)},{'param':'di','value':float(di)},{'param':'b','value':float(b)}]
    return fig_rt,fig_rc,params

# Custom parameter plotting
@app.callback(
    [Output('custom-param-table','data'), Output('custom-graph','figure')],
    Input('custom-button','n_clicks'),
    [State('qi-input','value'), State('di-input','value'), State('b-input','value'), State('data-table','data')]
)
def update_custom(n, qi_val, di_val, b_val, records):
    if not (qi_val is not None and di_val is not None and b_val is not None and records):
        return [], go.Figure()
    df = pd.DataFrame(records)
    t_existing, q_existing = df['Time'].values, df['Rate_bbl_per_day'].values
    t_fore = np.linspace(0, max(t_existing.max(), 0) + 24, 200)
    # Determine model based on custom b_val to avoid division by zero
    if abs(b_val) < 1e-6:
        # Exponential decline
        q_custom = arps_exponential(t_fore, qi_val, di_val)
        model_label = 'Exponential'
    elif abs(b_val - 1) < 1e-6:
        # Harmonic decline
        q_custom = arps_harmonic(t_fore, qi_val, di_val)
        model_label = 'Harmonic'
    else:
        # Hyperbolic decline
        q_custom = arps_hyperbolic(t_fore, qi_val, di_val, b_val)
        model_label = f'Hyperbolic (b={b_val:.2f})'
    # Table of custom parameters and model
    custom_params = [
        {'param':'qi','value':qi_val},
        {'param':'di','value':di_val},
        {'param':'b','value':b_val},
        {'param':'model','value':model_label}
    ]
    # Plot custom curve with original data
    fig = go.Figure([
        go.Scatter(x=t_fore, y=q_custom, mode='lines', name=model_label),
        go.Scatter(x=t_existing, y=q_existing, mode='markers', name='Original Data')
    ])
    fig.update_layout(
        title='Custom Decline Curve vs Original Data',
        xaxis_title='Time (months)', yaxis_title='Rate'
    )
    return custom_params, fig

if __name__=='__main__':
    app.run(debug=True)
