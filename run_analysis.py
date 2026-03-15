import mysql.connector
import pandas as pd
import json
import os
import matplotlib.pyplot as plt
import seaborn as sns

def create_and_save_plot(df, plot_info, output_path):
    plt.style.use('seaborn-v0_8-whitegrid')
    plt.figure(figsize=(12, 7))
    plot_type = plot_info.get("plot_type", "bar")

    if plot_type == "bar":
        # Ensure the x-axis is treated as a category to maintain order from SQL
        df[plot_info['x_col']] = df[plot_info['x_col']].astype(str)
        sns.barplot(data=df, x=plot_info['x_col'], y=plot_info['y_col'], palette='viridis')
        plt.xlabel(plot_info.get('xlabel', plot_info['x_col']), fontsize=12)
        plt.ylabel(plot_info.get('ylabel', plot_info['y_col']), fontsize=12)
        plt.xticks(rotation=45, ha='right')
    elif plot_type == "pie":
        # Ensure data is suitable for a pie chart
        if df[plot_info['values_col']].sum() > 0:
            plt.pie(df[plot_info['values_col']], labels=df[plot_info['labels_col']], autopct='%1.1f%%', startangle=140)
            plt.axis('equal')
        else:
            print("-> Pie chart skipped as data sum is zero.")
            plt.close()
            return
            
    plt.title(plot_info.get('title', 'Generated Plot'), fontsize=16)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()
    print(f"-> Plot saved to: '{output_path}'")

def create_correlation_matrix(df, output_dir):
    if df.empty:
        print("-> Correlation matrix skipped: No data.")
        return
    
    # Create a specific directory for the correlation matrix
    corr_dir = os.path.join(output_dir, '0_Correlation_Matrix')
    os.makedirs(corr_dir, exist_ok=True)
    
    plt.figure(figsize=(12, 8))
    corr_matrix = df.corr()
    sns.heatmap(corr_matrix, annot=True, cmap='coolwarm', fmt='.2f')
    plt.title('HelpDeskPro Feature Correlation Matrix', fontsize=16)
    plt.tight_layout()

    # Save the data and the plot
    corr_matrix.to_csv(os.path.join(corr_dir, 'correlation_matrix_data.csv'))
    plot_path = os.path.join(corr_dir, 'correlation_matrix_plot.png')
    plt.savefig(plot_path)
    plt.close()
    print(f"-> Correlation matrix assets saved in '{corr_dir}'")

def create_dashboard(dashboard_data, output_dir):
    # Create a specific directory for the dashboard
    dash_dir = os.path.join(output_dir, '0_Performance_Dashboard')
    os.makedirs(dash_dir, exist_ok=True)
    
    fig, axes = plt.subplots(2, 2, figsize=(20, 14))
    fig.suptitle('HelpDeskPro Performance Dashboard', fontsize=24)
    plt.style.use('seaborn-v0_8-whitegrid')

    # Plot 1: Tickets Over Time
    df_time = dashboard_data.get('_dashboard_kpi_tickets_over_time')
    if df_time is not None and not df_time.empty:
        axes[0, 0].plot(df_time['creation_date'], df_time['ticket_count'])
        axes[0, 0].set_title('Ticket Volume Over Time', fontsize=14)
        df_time.to_csv(os.path.join(dash_dir, 'dashboard_tickets_over_time_data.csv'), index=False)

    # Plot 2: Agent Performance
    df_agents = dashboard_data.get('_dashboard_kpi_agent_performance')
    if df_agents is not None and not df_agents.empty:
        sns.scatterplot(ax=axes[0, 1], data=df_agents, x='ticket_count', y='avg_satisfaction', hue='agent_id', palette='viridis', s=100)
        axes[0, 1].set_title('Agent Performance: Workload vs. Satisfaction', fontsize=14)
        df_agents.to_csv(os.path.join(dash_dir, 'dashboard_agent_performance_data.csv'), index=False)

    # Plot 3: Satisfaction Distribution
    df_sat = dashboard_data.get('_dashboard_kpi_satisfaction_distribution')
    if df_sat is not None and not df_sat.empty:
        sns.barplot(ax=axes[1, 0], data=df_sat, x='satisfaction_score', y='count', color='skyblue')
        axes[1, 0].set_title('Distribution of Customer Satisfaction Scores', fontsize=14)
        df_sat.to_csv(os.path.join(dash_dir, 'dashboard_satisfaction_dist_data.csv'), index=False)

    # Plot 4: Resolution Time Distribution
    df_corr = dashboard_data.get('_correlation_feature_table')
    if df_corr is not None and not df_corr.empty:
        sns.histplot(ax=axes[1, 1], data=df_corr, x='resolution_time_hours', kde=True, bins=30)
        axes[1, 1].set_title('Distribution of Ticket Resolution Times (Hours)', fontsize=14)
        # No need to save data again as it comes from correlation query

    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plot_path = os.path.join(dash_dir, 'performance_dashboard_plot.png')
    plt.savefig(plot_path)
    plt.close()
    print(f"-> Dashboard assets saved in '{dash_dir}'")

def execute_queries_from_json(json_path, db_config, output_dir='HelpDeskPro_Report_Assets'):
    results = {}
    dashboard_data = {}
    os.makedirs(output_dir, exist_ok=True)
    
    try:
        with open(json_path, 'r') as f:
            queries = json.load(f)
        conn = mysql.connector.connect(**db_config)
        print(f"Successfully connected to database '{db_config['database']}'.")
        
        for query_info in queries:
            q_name, sql = query_info['query_name'], query_info['sql']
            
            # Skip special queries in the main loop
            if q_name.startswith('_'):
                df = pd.read_sql(sql, conn)
                results[q_name] = df
                if q_name.startswith('_dashboard_'):
                    dashboard_data[q_name] = df
                continue

            print(f"\nProcessing query: '{q_name}'...")
            
            # Create a dedicated folder for this query
            query_dir = os.path.join(output_dir, q_name)
            os.makedirs(query_dir, exist_ok=True)

            try:
                df = pd.read_sql(sql, conn)
                results[q_name] = df
                
                # Save the data to a CSV file
                csv_path = os.path.join(query_dir, f"{q_name}_data.csv")
                df.to_csv(csv_path, index=False)
                print(f"-> Data saved to: '{csv_path}'")

                # Generate and save the plot if requested
                if "plot_info" in query_info and query_info["plot_info"].get("generate_plot"):
                    if not df.empty:
                        plot_path = os.path.join(query_dir, f"{q_name}_plot.png")
                        create_and_save_plot(df, query_info["plot_info"], plot_path)
                    else:
                        print("-> No plot generated as query returned no data.")

            except Exception as e:
                print(f"-> Error processing query '{q_name}': {e}")
                results[q_name] = pd.DataFrame()
        
        # --- Post-processing for special plots ---
        print("\nProcessing special summary plots...")
        if '_correlation_feature_table' in results:
            create_correlation_matrix(results['_correlation_feature_table'], output_dir)
        
        if dashboard_data:
            dashboard_data['_correlation_feature_table'] = results.get('_correlation_feature_table')
            create_dashboard(dashboard_data, output_dir)

    except Exception as err:
        print(f"An error occurred: {err}")
        return None
    finally:
        if 'conn' in locals() and conn.is_connected():
            conn.close()
            print("\nDatabase connection closed.")
    return results

if __name__ == '__main__':
    db_connection_config = {
        'host': 'localhost',
        'user': 'root',
        'password': '',
        'database': 'customer_support_analysis'
    }
    queries_file_path = 'queries.json'
    execute_queries_from_json(queries_file_path, db_connection_config)

    print("\n--- All assets have been generated in the 'HelpDeskPro_Report_Assets' folder. ---")
