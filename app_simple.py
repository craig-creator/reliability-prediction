import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import networkx as nx
from collections import defaultdict
from typing import Dict, List

st.set_page_config(page_title="SR-332 Reliability Tool", layout="wide")

# Simple component class
class Component:
    def __init__(self, level, name, part_num, qty, category, env, temp, method):
        self.level = level
        self.name = name
        self.part_number = part_num
        self.quantity = qty
        self.category = category
        self.environment = env
        self.temperature = temp
        self.method = method
        self.failure_rate = self._calculate_failure_rate()
    
    def _calculate_failure_rate(self):
        """Calculate failure rate for this component"""
        if self.category == 'Assembly':
            return 0.0  # Assemblies calculated from children
        
        # Base rates
        base_rates = {
            'Microcircuit': 50.0, 'Capacitor Ceramic': 5.0, 'Capacitor Electrolytic': 10.0,
            'Resistor Fixed': 2.0, 'Resistor Variable': 5.0, 'Inductor': 3.0,
            'Diode': 2.0, 'Transistor': 5.0, 'Connector': 10.0, 'Crystal': 20.0,
            'Relay': 50.0, 'Switch': 20.0, 'Transformer': 15.0
        }
        
        base = base_rates.get(self.category, 10.0)
        env_factor = {'GB': 1.0, 'GF': 2.0, 'GM': 5.0}.get(self.environment, 1.0)
        temp_factor = np.exp((self.temperature - 25) / 80)  # Simplified
        method_mult = {'I': 1.0, 'II': 0.7, 'III': 0.5}.get(self.method, 1.0)
        
        return base * env_factor * temp_factor * self.quantity * method_mult

class ReliabilityModel:
    def __init__(self):
        self.components: Dict[str, Component] = {}
        self.children: Dict[str, List[str]] = defaultdict(list)
        self.level_items: Dict[int, List[str]] = defaultdict(list)
    
    def add_component(self, key: str, component: Component, parent_key: str = None):
        self.components[key] = component
        self.level_items[component.level].append(key)
        if parent_key:
            self.children[parent_key].append(key)
    
    def get_failure_rate(self, key: str) -> float:
        """Get failure rate - if has children, sum them; otherwise return component's rate"""
        if key in self.children and len(self.children[key]) > 0:
            # Has children - sum them
            return sum(self.get_failure_rate(child_key) for child_key in self.children[key])
        else:
            # Leaf component - return its failure rate
            return self.components[key].failure_rate
    
    def get_level_1_items(self) -> List[str]:
        """Get all Level 1 items"""
        return self.level_items.get(1, [])

def parse_csv(df: pd.DataFrame, column_mapping: Dict[str, str]) -> ReliabilityModel:
    """Parse CSV and build model"""
    model = ReliabilityModel()
    
    # Map columns
    level_col = column_mapping['Level']
    name_col = column_mapping['Item_Name']
    part_col = column_mapping['Part_Number']
    qty_col = column_mapping['Quantity']
    cat_col = column_mapping['Category']
    env_col = column_mapping['Environment']
    temp_col = column_mapping['Temp_C']
    method_col = column_mapping['Method']
    parent_col = column_mapping.get('Parent', None)
    
    # Build name to key mapping for parent lookup
    name_to_key = {}
    rows = []
    
    for idx, row in df.iterrows():
        level = int(row[level_col])
        name = str(row[name_col])
        part_num = str(row[part_col])
        key = f"{level}_{name}_{part_num}"
        name_to_key[name] = key
        
        rows.append({
            'key': key,
            'level': level,
            'name': name,
            'part_num': part_num,
            'row': row
        })
    
    # Process rows
    for row_data in rows:
        row = row_data['row']
        key = row_data['key']
        
        qty = int(row[qty_col]) if pd.notna(row[qty_col]) else 1
        cat = str(row[cat_col])
        env = str(row[env_col])
        temp = float(row[temp_col]) if pd.notna(row[temp_col]) else 25.0
        method = str(row[method_col]) if pd.notna(row[method_col]) else 'I'
        
        # Find parent
        parent_key = None
        if parent_col and parent_col in df.columns:
            parent_name = str(row[parent_col]) if pd.notna(row[parent_col]) else None
            if parent_name and parent_name.strip() and parent_name.lower() != 'nan':
                parent_key = name_to_key.get(parent_name)
        
        comp = Component(
            row_data['level'], row_data['name'], row_data['part_num'],
            qty, cat, env, temp, method
        )
        
        model.add_component(key, comp, parent_key)
    
    return model

def main():
    st.title("📊 Telcordia SR-332 Reliability Prediction Tool")
    
    if 'model' not in st.session_state:
        st.session_state.model = None
    
    # Sidebar
    with st.sidebar:
        st.header("📁 Upload CSV")
        uploaded_file = st.file_uploader("Upload BOM CSV", type=['csv'])
        
        if uploaded_file:
            df = pd.read_csv(uploaded_file)
            st.success(f"✅ Loaded {len(df)} rows")
            
            # Column mapping
            st.subheader("Column Mapping")
            cols = list(df.columns)
            
            level_col = st.selectbox("Level", [''] + cols, index=cols.index('Level') + 1 if 'Level' in cols else 0)
            name_col = st.selectbox("Item Name", [''] + cols, index=cols.index('Item_Name') + 1 if 'Item_Name' in cols else 0)
            part_col = st.selectbox("Part Number", [''] + cols, index=cols.index('Part_Number') + 1 if 'Part_Number' in cols else 0)
            qty_col = st.selectbox("Quantity", [''] + cols, index=cols.index('Quantity') + 1 if 'Quantity' in cols else 0)
            cat_col = st.selectbox("Category", [''] + cols, index=cols.index('Category') + 1 if 'Category' in cols else 0)
            env_col = st.selectbox("Environment", [''] + cols, index=cols.index('Environment') + 1 if 'Environment' in cols else 0)
            temp_col = st.selectbox("Temperature", [''] + cols, index=cols.index('Temp_C') + 1 if 'Temp_C' in cols else 0)
            method_col = st.selectbox("Method", [''] + cols, index=cols.index('Method') + 1 if 'Method' in cols else 0)
            parent_col = st.selectbox("Parent (Optional)", [''] + cols, index=cols.index('Parent') + 1 if 'Parent' in cols else 0)
            
            if st.button("🔧 Build Model", type="primary"):
                if all([level_col, name_col, part_col, qty_col, cat_col, env_col, temp_col, method_col]):
                    try:
                        column_mapping = {
                            'Level': level_col,
                            'Item_Name': name_col,
                            'Part_Number': part_col,
                            'Quantity': qty_col,
                            'Category': cat_col,
                            'Environment': env_col,
                            'Temp_C': temp_col,
                            'Method': method_col,
                            'Parent': parent_col if parent_col else None
                        }
                        
                        model = parse_csv(df, column_mapping)
                        st.session_state.model = model
                        
                        # Verify
                        level1 = model.get_level_1_items()
                        if level1:
                            total = sum(model.get_failure_rate(k) for k in level1)
                            st.success(f"✅ Model built! Total: {total:.2f} FITs")
                        else:
                            st.error("No Level 1 items found!")
                    except Exception as e:
                        st.error(f"Error: {str(e)}")
                        import traceback
                        st.code(traceback.format_exc())
                else:
                    st.error("Please map all required columns")
            
            st.dataframe(df.head(10))
    
    # Main content
    if st.session_state.model is None:
        st.info("👈 Upload a CSV file and map columns to get started")
    else:
        model = st.session_state.model
        
        # Overview
        st.header("📈 Reliability Overview")
        
        level1_items = model.get_level_1_items()
        total_failure_rate = sum(model.get_failure_rate(k) for k in level1_items) if level1_items else 0.0
        
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("Total Failure Rate", f"{total_failure_rate:.2f} FITs")
        with col2:
            mttf_hours = 1e9 / total_failure_rate if total_failure_rate > 0 else 0
            st.metric("MTTF", f"{mttf_hours:,.0f} hours")
        with col3:
            mttf_years = mttf_hours / 8760 if mttf_hours > 0 else 0
            st.metric("MTTF", f"{mttf_years:,.1f} years")
        with col4:
            reliability = np.exp(-total_failure_rate * 8760 / 1e9) if total_failure_rate > 0 else 0
            st.metric("Reliability (1yr)", f"{reliability*100:.2f}%")
        
        # Level 1 breakdown
        st.subheader("Level 1 Items")
        level1_data = []
        for key in level1_items:
            comp = model.components[key]
            fr = model.get_failure_rate(key)
            level1_data.append({
                'Item': comp.name,
                'Part Number': comp.part_number,
                'Failure Rate (FITs)': fr,
                'MTTF (years)': (1e9 / fr / 8760) if fr > 0 else 0
            })
        
        if level1_data:
            st.dataframe(pd.DataFrame(level1_data), use_container_width=True)
        
        # Component details
        st.subheader("All Components")
        all_data = []
        for key, comp in model.components.items():
            fr = model.get_failure_rate(key)
            all_data.append({
                'Level': comp.level,
                'Name': comp.name,
                'Part Number': comp.part_number,
                'Category': comp.category,
                'Failure Rate (FITs)': fr
            })
        
        st.dataframe(pd.DataFrame(all_data), use_container_width=True)

if __name__ == "__main__":
    main()
