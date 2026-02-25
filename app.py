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
    def __init__(self, level, name, part_num, qty, category, env='GB', temp=25.0, method='I', unit='each'):
        self.level = level
        self.name = name
        self.part_number = part_num
        self.quantity = qty
        self.category = category
        self.environment = env
        self.temperature = temp
        self.method = method
        self.unit = str(unit).lower().strip() if unit else 'each'
        self.failure_rate = self._calculate_failure_rate()
    
    def update_parameters(self, env=None, temp=None, method=None):
        """Update environment, temperature, or method and recalculate"""
        if env is not None:
            self.environment = env
        if temp is not None:
            self.temperature = temp
        if method is not None:
            self.method = method
        self.failure_rate = self._calculate_failure_rate()
    
    def _calculate_failure_rate(self):
        """Calculate failure rate for this component"""
        if self.category == 'Assembly':
            return 0.0  # Assemblies calculated from children
        
        # Base rates for electronic components (Telcordia SR-332)
        base_rates = {
            'Microcircuit': 50.0, 'Capacitor Ceramic': 5.0, 'Capacitor Electrolytic': 10.0,
            'Resistor Fixed': 2.0, 'Resistor Variable': 5.0, 'Inductor': 3.0,
            'Diode': 2.0, 'Transistor': 5.0, 'Connector': 10.0, 'Crystal': 20.0,
            'Relay': 50.0, 'Switch': 20.0, 'Transformer': 15.0
        }
        
        # Mechanical/non-electronic items - zero or negligible failure rate
        # These items don't contribute to electronic system reliability failures
        mechanical_categories = [
            'Mechanical Part', 'Mechanical Assembly', 'Mechanical', 'Mechanical\\Mechanical Part',
            'Tape', 'Adhesive', 'Fastener', 'Screw', 'Bolt', 'Nut', 'Washer',
            'Label', 'Sticker', 'Marking', 'Artwork', 'Artwork Part', 'Artwork\\Artwork Part',
            'Cable', 'Wire', 'Harness', 'Cable Assembly',
            'Enclosure', 'Housing', 'Cover', 'Panel', 'Bracket',
            'Gasket', 'Seal', 'O-Ring', 'Spacer', 'Standoff',
            'Foam', 'Padding', 'Insulation', 'Shield', 'Item'
        ]
        
        # Mechanical keywords in component names
        mechanical_keywords = [
            'tape', 'adhesive', 'double sided', '3m', 'fastener', 'screw', 'bolt', 'nut',
            'washer', 'label', 'sticker', 'marking', 'artwork', 'cable', 'wire',
            'harness', 'enclosure', 'housing', 'cover', 'panel', 'bracket',
            'gasket', 'seal', 'o-ring', 'spacer', 'standoff', 'foam', 'padding'
        ]
        
        # Check if category is mechanical (case-insensitive)
        category_lower = self.category.lower().strip()
        name_lower = self.name.lower().strip()
        
        # Check category match
        is_mechanical_category = any(mech.lower() in category_lower or category_lower in mech.lower() 
                                     for mech in mechanical_categories)
        
        # Check if name contains mechanical keywords
        is_mechanical_name = any(keyword in name_lower for keyword in mechanical_keywords)
        
        if is_mechanical_category or is_mechanical_name:
            # Mechanical items have zero failure rate for electronic reliability calculations
            return 0.0
        
        base = base_rates.get(self.category, 10.0)
        env_factor = {'GB': 1.0, 'GF': 2.0, 'GM': 5.0, 'NS': 8.0, 'NU': 12.0,
                     'AIC': 3.0, 'AIF': 8.0, 'AUC': 4.0, 'AUF': 12.0, 'ARW': 15.0,
                     'SF': 1.5, 'MF': 2.0}.get(self.environment, 1.0)
        temp_factor = np.exp((self.temperature - 25) / 80)  # Simplified
        method_mult = {'I': 1.0, 'II': 0.7, 'III': 0.5}.get(self.method, 1.0)
        
        # Only multiply by quantity for discrete units (each, pcs, units, etc.)
        # For continuous units (length, area, volume), use quantity = 1
        discrete_units = ['each', 'ea', 'pcs', 'pieces', 'units', 'unit', 'pc', 'item', 'items']
        if self.unit in discrete_units:
            qty_multiplier = self.quantity
        else:
            # For continuous units, treat as single item
            # Note: For length-based components, you may want to adjust base rate per unit length
            qty_multiplier = 1
        
        return base * env_factor * temp_factor * qty_multiplier * method_mult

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
            # Has children - sum them recursively
            return sum(self.get_failure_rate(child_key) for child_key in self.children[key])
        else:
            # Leaf component - return its failure rate
            return self.components[key].failure_rate
    
    def get_level_1_items(self) -> List[str]:
        """Get all Level 1 items"""
        return self.level_items.get(1, [])
    
    def get_top_level_items(self) -> List[str]:
        """Get top-level items (lowest level number)"""
        if not self.level_items:
            return []
        min_level = min(self.level_items.keys())
        return self.level_items.get(min_level, [])

def parse_csv(df: pd.DataFrame, column_mapping: Dict[str, str]) -> ReliabilityModel:
    """Parse CSV and build model"""
    model = ReliabilityModel()
    
    # Map columns
    level_col = column_mapping['Level']
    name_col = column_mapping['Item_Name']
    part_col = column_mapping['Part_Number']
    qty_col = column_mapping['Quantity']
    cat_col = column_mapping['Category']
    unit_col = column_mapping.get('Unit', None)
    env_col = column_mapping.get('Environment', None)
    temp_col = column_mapping.get('Temp_C', None)
    method_col = column_mapping.get('Method', None)
    parent_col = column_mapping.get('Parent', None)
    defaults = column_mapping.get('Defaults', {'Environment': 'GB', 'Temperature': 25.0, 'Method': 'I'})
    
    # Build name to key mapping for parent lookup
    name_to_key = {}
    rows = []
    
    for idx, row in df.iterrows():
        level = int(row[level_col])
        # Skip negative levels (these appear to be duplicates/alternate entries)
        if level < 0:
            continue
        name = str(row[name_col])
        part_num = str(row[part_col])
        key = f"{level}_{name}_{part_num}"
        name_to_key[name] = key
        
        rows.append({
            'key': key,
            'level': level,
            'name': name,
            'part_num': part_num,
            'row': row,
            'index': idx  # Keep original index for debugging
        })
    
    # Track the most recent parent at each level as we process rows
    level_parents = {}  # level -> most recent component key at that level
    
    # Process rows in order to build hierarchy
    for curr_idx, row_data in enumerate(rows):
        row = row_data['row']
        key = row_data['key']
        level = row_data['level']
        
        qty = float(row[qty_col]) if pd.notna(row[qty_col]) else 1.0
        cat = str(row[cat_col])
        
        # Handle optional columns with defaults
        env = defaults.get('Environment', 'GB')
        if env_col and env_col in df.columns:
            env_val = row[env_col]
            if pd.notna(env_val) and str(env_val).strip() and str(env_val).lower() != 'nan':
                env = str(env_val).strip()
        
        temp = defaults.get('Temperature', 25.0)
        if temp_col and temp_col in df.columns:
            temp_val = row[temp_col]
            if pd.notna(temp_val):
                try:
                    temp = float(temp_val)
                except:
                    temp = defaults.get('Temperature', 25.0)
        
        method = defaults.get('Method', 'I')
        if method_col and method_col in df.columns:
            method_val = row[method_col]
            if pd.notna(method_val) and str(method_val).strip() and str(method_val).lower() != 'nan':
                method = str(method_val).strip()
        
        # Handle unit of measure
        unit = 'each'
        if unit_col and unit_col in df.columns:
            unit_val = row[unit_col]
            if pd.notna(unit_val) and str(unit_val).strip() and str(unit_val).lower() != 'nan':
                unit = str(unit_val).strip()
        
        # Find parent - try multiple methods
        parent_key = None
        
        # Method 1: Use Parent column if available
        if parent_col and parent_col in df.columns:
            parent_name = str(row[parent_col]) if pd.notna(row[parent_col]) else None
            if parent_name and parent_name.strip() and parent_name.lower() != 'nan':
                # Try exact match first
                parent_key = name_to_key.get(parent_name)
                # Try case-insensitive match
                if not parent_key:
                    for name, key in name_to_key.items():
                        if name.lower() == parent_name.lower():
                            parent_key = key
                            break
        
        # Method 2: If no parent found and level > 0, infer from level hierarchy
        # Find the most recent component at level-1 that appeared before this one
        if not parent_key and level > 0:
            target_parent_level = level - 1
            # Look backwards through rows to find the most recent parent
            for i in range(curr_idx - 1, -1, -1):
                prev_row_data = rows[i]
                if prev_row_data['level'] == target_parent_level:
                    parent_key = prev_row_data['key']
                    break
        
        comp = Component(
            level, row_data['name'], row_data['part_num'],
            qty, cat, env, temp, method, unit
        )
        
        model.add_component(key, comp, parent_key)
        
        # Update level_parents - this component becomes the parent for its level
        # This helps subsequent children find their parent
        level_parents[level] = key
    
    # Post-process: Rebuild parent-child relationships based on level hierarchy
    # This ensures Level N components only have Level N+1 children
    model.children = defaultdict(list)
    
    # Track the most recent parent at each level as we process rows
    # This helps us correctly assign children to their parents
    level_parent_stack = {}  # level -> list of component keys at that level (stack)
    
    # Rebuild hierarchy: for each component, find its parent based on level and row order
    for curr_idx, row_data in enumerate(rows):
        key = row_data['key']
        level = row_data['level']
        
        # Skip top-level items (level 0 or minimum level)
        if level > 0:
            target_parent_level = level - 1
            
            # Find the most recent parent at target_parent_level
            # Look backwards through rows to find the most recent parent
            parent_key = None
            
            # Search backwards from current position
            for i in range(curr_idx - 1, -1, -1):
                prev_row_data = rows[i]
                if prev_row_data['level'] == target_parent_level:
                    parent_key = prev_row_data['key']
                    break
            
            if parent_key and parent_key in model.components:
                model.children[parent_key].append(key)
    
    # Final verification: Ensure Level N components only have Level N+1 children
    # Also remove any invalid relationships
    for parent_key, child_keys in list(model.children.items()):
        if parent_key not in model.components:
            del model.children[parent_key]
            continue
        parent_comp = model.components[parent_key]
        valid_children = []
        for child_key in child_keys:
            if child_key not in model.components:
                continue
            child_comp = model.components[child_key]
            # Child should be exactly one level below parent
            if child_comp.level == parent_comp.level + 1:
                valid_children.append(child_key)
        # Update children list
        if valid_children:
            model.children[parent_key] = valid_children
        else:
            # Remove parent if it has no valid children
            del model.children[parent_key]
    
    return model

def create_rbd_for_component(model: ReliabilityModel, component_key: str, levels_to_show: List[int] = None):
    """Create Reliability Block Diagram for a specific component and its children
    
    Args:
        model: ReliabilityModel instance
        component_key: Key of the component to display
        levels_to_show: List of level numbers to display (e.g., [0, 1]). If None, shows all levels.
    """
    fig, ax = plt.subplots(figsize=(14, 10))
    G = nx.DiGraph()
    pos = {}
    
    if levels_to_show is None:
        levels_to_show = sorted(model.level_items.keys())
    
    max_selected_level = max(levels_to_show)
    
    def add_component_recursive(parent_key, x_pos, y_pos, visited=None):
        """Recursively add component and its children to the graph"""
        if visited is None:
            visited = set()
        
        if parent_key in visited:
            return y_pos
        
        visited.add(parent_key)
        comp = model.components[parent_key]
        
        # Only add if component is in selected levels
        if comp.level not in levels_to_show or comp.level > max_selected_level:
            return y_pos
        
        G.add_node(parent_key)
        pos[parent_key] = (x_pos, y_pos)
        
        # Get children
        children = model.children.get(parent_key, [])
        filtered_children = []
        for child_key in children:
            child_comp = model.components[child_key]
            if child_comp.level in levels_to_show and child_comp.level <= max_selected_level:
                filtered_children.append(child_key)
        
        # Add children (but don't go deeper - only 1 level deep)
        current_y = y_pos
        for i, child_key in enumerate(filtered_children):
            child_comp = model.components[child_key]
            # Only add direct children, don't recurse further
            G.add_node(child_key)
            pos[child_key] = (x_pos + 1, current_y)
            G.add_edge(parent_key, child_key)
            current_y -= 0.8
        
        return current_y
    
    # Start building from the selected component
    y_start = 0
    add_component_recursive(component_key, 0, y_start)
    
    # Draw
    node_colors = ['lightblue' if model.components[n].category == 'Assembly' else 'lightgreen' 
                   for n in G.nodes()]
    
    nx.draw(G, pos, ax=ax, with_labels=False, node_color=node_colors,
            node_size=3000, font_size=8, arrows=True, edge_color='gray', width=2)
    
    # Add labels with reliability figures
    for node, (x, y) in pos.items():
        comp = model.components[node]
        fr = model.get_failure_rate(node)
        mttf_years = (1e9 / fr / 8760) if fr > 0 else 0
        reliability_1yr = np.exp(-fr * 8760 / 1e9) if fr > 0 else 1.0
        
        label = f"{comp.name}\n{fr:.1f} FITs\nMTTF: {mttf_years:.1f}yr\nR(1yr): {reliability_1yr*100:.1f}%"
        ax.text(x, y, label, ha='center', va='center',
                bbox=dict(boxstyle='round,pad=0.5', facecolor='white', alpha=0.9),
                fontsize=8)
    
    ax.set_title('Reliability Block Diagram (with Reliability Metrics)', fontsize=14, fontweight='bold')
    ax.axis('off')
    
    return fig

def generate_reliability_recommendations(model: ReliabilityModel) -> str:
    """Generate reliability improvement recommendations based on analysis"""
    top_level_items = model.get_top_level_items()
    total_failure_rate = sum(model.get_failure_rate(k) for k in top_level_items) if top_level_items else 0.0
    
    # Calculate reliability metrics
    mttf_years = (1e9 / total_failure_rate / 8760) if total_failure_rate > 0 else 0
    reliability_1yr = np.exp(-total_failure_rate * 8760 / 1e9) if total_failure_rate > 0 else 1.0
    reliability_5yr = np.exp(-total_failure_rate * 5 * 8760 / 1e9) if total_failure_rate > 0 else 1.0
    
    # Analyze components
    component_analysis = []
    for key, comp in model.components.items():
        fr = model.get_failure_rate(key)
        has_children = key in model.children and len(model.children[key]) > 0
        
        # Skip assemblies (they're calculated from children)
        if has_children:
            continue
            
        component_analysis.append({
            'key': key,
            'name': comp.name,
            'part_number': comp.part_number,
            'level': comp.level,
            'category': comp.category,
            'failure_rate': fr,
            'quantity': comp.quantity,
            'environment': comp.environment,
            'temperature': comp.temperature,
            'method': comp.method,
            'contribution': (fr / total_failure_rate * 100) if total_failure_rate > 0 else 0
        })
    
    # Sort by failure rate (highest first)
    component_analysis.sort(key=lambda x: x['failure_rate'], reverse=True)
    
    # Analyze assemblies
    assembly_analysis = []
    for key, comp in model.components.items():
        has_children = key in model.children and len(model.children[key]) > 0
        if has_children:
            fr = model.get_failure_rate(key)
            child_count = len(model.children[key])
            assembly_analysis.append({
                'key': key,
                'name': comp.name,
                'part_number': comp.part_number,
                'level': comp.level,
                'failure_rate': fr,
                'child_count': child_count,
                'contribution': (fr / total_failure_rate * 100) if total_failure_rate > 0 else 0
            })
    
    assembly_analysis.sort(key=lambda x: x['failure_rate'], reverse=True)
    
    # Generate report
    report = []
    report.append("=" * 80)
    report.append("RELIABILITY REVIEW & IMPROVEMENT RECOMMENDATIONS")
    report.append("=" * 80)
    report.append("")
    report.append(f"Report Generated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}")
    report.append("")
    
    # Executive Summary
    report.append("EXECUTIVE SUMMARY")
    report.append("-" * 80)
    report.append(f"Total System Failure Rate: {total_failure_rate:.2f} FITs")
    report.append(f"Mean Time To Failure (MTTF): {mttf_years:.2f} years")
    report.append(f"Reliability (1 year): {reliability_1yr*100:.2f}%")
    report.append(f"Reliability (5 years): {reliability_5yr*100:.2f}%")
    report.append("")
    
    # Reliability Assessment
    if reliability_1yr >= 0.99:
        assessment = "EXCELLENT"
        color_note = "System reliability meets or exceeds 99% target."
    elif reliability_1yr >= 0.95:
        assessment = "GOOD"
        color_note = "System reliability is acceptable but could be improved."
    elif reliability_1yr >= 0.90:
        assessment = "FAIR"
        color_note = "System reliability is below optimal. Improvements recommended."
    else:
        assessment = "POOR"
        color_note = "System reliability is significantly below target. Immediate action required."
    
    report.append(f"Reliability Assessment: {assessment}")
    report.append(f"Note: {color_note}")
    report.append("")
    
    # Top Contributors
    report.append("TOP FAILURE RATE CONTRIBUTORS")
    report.append("-" * 80)
    report.append("")
    report.append("Top 10 Components by Failure Rate:")
    report.append("")
    for i, comp in enumerate(component_analysis[:10], 1):
        report.append(f"{i}. {comp['name']} ({comp['part_number']})")
        report.append(f"   - Failure Rate: {comp['failure_rate']:.2f} FITs ({comp['contribution']:.1f}% of total)")
        report.append(f"   - Level: {comp['level']}, Category: {comp['category']}")
        report.append(f"   - Quantity: {comp['quantity']}, Environment: {comp['environment']}, Temp: {comp['temperature']}°C")
        report.append(f"   - Method: {comp['method']}")
        report.append("")
    
    # Top Assemblies
    if assembly_analysis:
        report.append("Top 5 Assemblies by Failure Rate:")
        report.append("")
        for i, assy in enumerate(assembly_analysis[:5], 1):
            report.append(f"{i}. {assy['name']} ({assy['part_number']})")
            report.append(f"   - Failure Rate: {assy['failure_rate']:.2f} FITs ({assy['contribution']:.1f}% of total)")
            report.append(f"   - Level: {assy['level']}, Children: {assy['child_count']}")
            report.append("")
    
    # Recommendations
    report.append("=" * 80)
    report.append("RECOMMENDATIONS FOR RELIABILITY IMPROVEMENT")
    report.append("=" * 80)
    report.append("")
    
    rec_num = 1
    
    # High failure rate components
    high_fr_threshold = total_failure_rate * 0.05  # Components contributing >5% of total
    high_fr_components = [c for c in component_analysis if c['failure_rate'] >= high_fr_threshold]
    
    if high_fr_components:
        report.append(f"{rec_num}. ADDRESS HIGH FAILURE RATE COMPONENTS")
        report.append("")
        report.append("   The following components contribute significantly to system failure rate:")
        report.append("")
        for comp in high_fr_components[:5]:
            report.append(f"   - {comp['name']} ({comp['part_number']}): {comp['failure_rate']:.2f} FITs")
        report.append("")
        report.append("   Recommendations:")
        report.append("   • Consider using higher quality components (upgrade to Method II or III)")
        report.append("   • Evaluate redundancy options for critical components")
        report.append("   • Review component selection - consider lower failure rate alternatives")
        report.append("   • Verify quantities are correct (check unit of measure)")
        report.append("")
        rec_num += 1
    
    # Method I components (can be improved)
    method_i_components = [c for c in component_analysis if c['method'] == 'I' and c['failure_rate'] > 0]
    if method_i_components:
        report.append(f"{rec_num}. UPGRADE METHOD I COMPONENTS TO METHOD II/III")
        report.append("")
        report.append(f"   {len(method_i_components)} components are using Method I (generic failure rates).")
        report.append("   Upgrading to Method II (with lab data) or Method III (with field data)")
        report.append("   can reduce failure rates by 30-50%.")
        report.append("")
        report.append("   Top candidates for upgrade:")
        for comp in sorted(method_i_components, key=lambda x: x['failure_rate'], reverse=True)[:5]:
            potential_reduction = comp['failure_rate'] * 0.35  # 35% reduction estimate
            report.append(f"   - {comp['name']} ({comp['part_number']}): Current {comp['failure_rate']:.2f} FITs")
            report.append(f"     Potential reduction: ~{potential_reduction:.2f} FITs (to {comp['failure_rate'] - potential_reduction:.2f} FITs)")
        report.append("")
        report.append("   Action: Collect lab test data or field data for these components.")
        report.append("")
        rec_num += 1
    
    # High temperature components
    high_temp_components = [c for c in component_analysis if c['temperature'] > 50 and c['failure_rate'] > 0]
    if high_temp_components:
        report.append(f"{rec_num}. REDUCE OPERATING TEMPERATURES")
        report.append("")
        report.append(f"   {len(high_temp_components)} components operate above 50°C.")
        report.append("   High temperatures significantly increase failure rates.")
        report.append("")
        report.append("   Components with elevated temperatures:")
        for comp in sorted(high_temp_components, key=lambda x: x['temperature'], reverse=True)[:5]:
            report.append(f"   - {comp['name']} ({comp['part_number']}): {comp['temperature']}°C, {comp['failure_rate']:.2f} FITs")
        report.append("")
        report.append("   Recommendations:")
        report.append("   • Improve thermal management (heat sinks, fans, thermal pads)")
        report.append("   • Relocate components to cooler areas of the system")
        report.append("   • Consider components rated for higher temperatures")
        report.append("   • Review thermal design and airflow")
        report.append("")
        rec_num += 1
    
    # Harsh environment components
    harsh_envs = ['NS', 'NU', 'AIF', 'AUF', 'ARW', 'MF']
    harsh_env_components = [c for c in component_analysis if c['environment'] in harsh_envs and c['failure_rate'] > 0]
    if harsh_env_components:
        report.append(f"{rec_num}. MITIGATE HARSH ENVIRONMENTAL CONDITIONS")
        report.append("")
        report.append(f"   {len(harsh_env_components)} components are in harsh environments.")
        report.append("")
        report.append("   Components in harsh environments:")
        for comp in sorted(harsh_env_components, key=lambda x: x['failure_rate'], reverse=True)[:5]:
            env_names = {'NS': 'Naval Sheltered', 'NU': 'Naval Unsheltered', 'AIF': 'Airborne Inhabited Fighter',
                        'AUF': 'Airborne Uninhabited Fighter', 'ARW': 'Airborne Rotary Wing', 'MF': 'Missile Flight'}
            env_name = env_names.get(comp['environment'], comp['environment'])
            report.append(f"   - {comp['name']} ({comp['part_number']}): {env_name} ({comp['environment']}), {comp['failure_rate']:.2f} FITs")
        report.append("")
        report.append("   Recommendations:")
        report.append("   • Add protective enclosures or conformal coating")
        report.append("   • Use components specifically rated for harsh environments")
        report.append("   • Consider environmental control systems")
        report.append("   • Review if environment classification is correct")
        report.append("")
        rec_num += 1
    
    # High quantity components
    high_qty_components = [c for c in component_analysis if c['quantity'] > 10 and c['failure_rate'] > 0]
    if high_qty_components:
        report.append(f"{rec_num}. REVIEW HIGH QUANTITY COMPONENTS")
        report.append("")
        report.append(f"   {len(high_qty_components)} components have quantities > 10.")
        report.append("   Verify quantities are correct and unit of measure is appropriate.")
        report.append("")
        report.append("   High quantity components:")
        for comp in sorted(high_qty_components, key=lambda x: x['quantity'], reverse=True)[:5]:
            report.append(f"   - {comp['name']} ({comp['part_number']}): Qty={comp['quantity']}, {comp['failure_rate']:.2f} FITs")
        report.append("")
        report.append("   Action: Verify quantities and unit of measure in BOM.")
        report.append("")
        rec_num += 1
    
    # Redundancy opportunities
    if reliability_1yr < 0.95:
        report.append(f"{rec_num}. CONSIDER REDUNDANCY FOR CRITICAL ASSEMBLIES")
        report.append("")
        report.append("   System reliability is below 95%. Redundancy can significantly improve reliability.")
        report.append("")
        report.append("   Top candidates for redundancy:")
        for assy in assembly_analysis[:3]:
            # Calculate improvement with redundancy (parallel)
            current_rel = np.exp(-assy['failure_rate'] * 8760 / 1e9)
            redundant_rel = 1 - (1 - current_rel) ** 2
            improvement = (redundant_rel - current_rel) * 100
            report.append(f"   - {assy['name']} ({assy['part_number']}):")
            report.append(f"     Current reliability: {current_rel*100:.2f}%")
            report.append(f"     With redundancy: {redundant_rel*100:.2f}% (improvement: +{improvement:.2f}%)")
        report.append("")
        report.append("   Note: Redundancy increases cost and complexity. Evaluate cost-benefit.")
        report.append("")
        rec_num += 1
    
    # Summary
    report.append("=" * 80)
    report.append("SUMMARY")
    report.append("=" * 80)
    report.append("")
    report.append(f"Total Recommendations: {rec_num - 1}")
    report.append("")
    report.append("Priority Actions:")
    report.append("1. Address components contributing >5% to total failure rate")
    report.append("2. Upgrade Method I components to Method II/III where possible")
    report.append("3. Reduce operating temperatures for high-temperature components")
    report.append("4. Review and verify component quantities and units")
    report.append("")
    report.append("Expected Impact:")
    if method_i_components:
        total_method_i_fr = sum(c['failure_rate'] for c in method_i_components)
        potential_reduction = total_method_i_fr * 0.35
        new_total = total_failure_rate - potential_reduction
        new_reliability = np.exp(-new_total * 8760 / 1e9)
        report.append(f"• Upgrading Method I components could reduce failure rate by ~{potential_reduction:.2f} FITs")
        report.append(f"• New system failure rate: {new_total:.2f} FITs")
        report.append(f"• New 1-year reliability: {new_reliability*100:.2f}%")
    report.append("")
    report.append("=" * 80)
    
    return "\n".join(report)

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
            
            # Intelligent column mapping
            st.subheader("Column Mapping")
            cols = list(df.columns)
            
            def find_best_match(target_names, available_cols):
                """Find best matching column from available columns"""
                target_names_lower = [t.lower().replace('_', ' ').replace('-', ' ') for t in target_names]
                available_lower = [c.lower().replace('_', ' ').replace('-', ' ') for c in available_cols]
                
                for target in target_names_lower:
                    for i, avail in enumerate(available_lower):
                        if target in avail or avail in target:
                            return available_cols[i]
                return None
            
            # Auto-detect columns
            level_col_auto = find_best_match(['level', 'hierarchy', 'lvl'], cols)
            name_col_auto = find_best_match(['item name', 'name', 'item', 'component name', 'description'], cols)
            part_col_auto = find_best_match(['item number', 'item num', 'itemno', 'item_no', 'part number', 'part num', 'partno', 'part_no', 'part', 'pn'], cols)
            qty_col_auto = find_best_match(['quantity', 'qty', 'qty.', 'count', 'num'], cols)
            cat_col_auto = find_best_match(['category', 'cat', 'type', 'component type', 'class'], cols)
            unit_col_auto = find_best_match(['unit', 'unit of measure', 'uom', 'units', 'measure'], cols)
            env_col_auto = find_best_match(['environment', 'env', 'environmental', 'cond', 'condition'], cols)
            temp_col_auto = find_best_match(['temp', 'temperature', 'temp_c', 'temp c', 'temp°c', 'temp c'], cols)
            method_col_auto = find_best_match(['method', 'meth', 'calc method', 'calculation method'], cols)
            parent_col_auto = find_best_match(['parent', 'parent name', 'parent item', 'assembly'], cols)
            
            # Get indices for selectboxes
            def get_index(col_name, cols_list):
                if col_name and col_name in cols_list:
                    return cols_list.index(col_name) + 1
                return 0
            
            level_col = st.selectbox("Level", [''] + cols, index=get_index(level_col_auto, cols))
            name_col = st.selectbox("Item Name", [''] + cols, index=get_index(name_col_auto, cols))
            part_col = st.selectbox("Part Number", [''] + cols, index=get_index(part_col_auto, cols))
            qty_col = st.selectbox("Quantity", [''] + cols, index=get_index(qty_col_auto, cols))
            cat_col = st.selectbox("Category", [''] + cols, index=get_index(cat_col_auto, cols))
            unit_col = st.selectbox("Unit of Measure (Optional)", [''] + cols, index=get_index(unit_col_auto, cols))
            env_col = st.selectbox("Environment", [''] + cols, index=get_index(env_col_auto, cols))
            temp_col = st.selectbox("Temperature", [''] + cols, index=get_index(temp_col_auto, cols))
            method_col = st.selectbox("Method", [''] + cols, index=get_index(method_col_auto, cols))
            parent_col = st.selectbox("Parent (Optional)", [''] + cols, index=get_index(parent_col_auto, cols))
            
            # Show auto-detection results
            if any([level_col_auto, name_col_auto, part_col_auto, qty_col_auto, cat_col_auto, env_col_auto, temp_col_auto, method_col_auto]):
                st.info("💡 Auto-detected columns (you can change them if needed)")
            
            # Default values for optional fields
            st.subheader("Default Values (if columns not mapped)")
            default_env = st.selectbox("Default Environment", ['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'], index=0)
            default_temp = st.number_input("Default Temperature (°C)", value=25.0, min_value=-40.0, max_value=150.0, step=1.0)
            default_method = st.selectbox("Default Method", ['I', 'II', 'III'], index=0)
            
            if st.button("🔧 Build Model", type="primary"):
                # Required columns only
                if all([level_col, name_col, part_col, qty_col, cat_col]):
                    try:
                        column_mapping = {
                            'Level': level_col,
                            'Item_Name': name_col,
                            'Part_Number': part_col,
                            'Quantity': qty_col,
                            'Category': cat_col,
                            'Unit': unit_col if unit_col else None,
                            'Environment': env_col if env_col else None,
                            'Temp_C': temp_col if temp_col else None,
                            'Method': method_col if method_col else None,
                            'Parent': parent_col if parent_col else None,
                            'Defaults': {
                                'Environment': default_env,
                                'Temperature': default_temp,
                                'Method': default_method
                            }
                        }
                        
                        model = parse_csv(df, column_mapping)
                        st.session_state.model = model
                        st.session_state.defaults = {
                            'Environment': default_env,
                            'Temperature': default_temp,
                            'Method': default_method
                        }
                        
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
                    st.error("Please map required columns: Level, Item Name, Part Number, Quantity, Category")
            
            st.dataframe(df.head(10))
    
    # Main content
    if st.session_state.model is None:
        st.info("👈 Upload a CSV file and map columns to get started")
        st.markdown("""
        ### Expected CSV Format
        
        Your CSV should contain these columns:
        - **Level**: Hierarchy level (1 = Top Level, 2 = Sub-assembly, 3+ = Components)
        - **Item_Name**: Name of the item
        - **Part_Number**: Part identifier
        - **Quantity**: Number of units
        - **Category**: Component category (e.g., 'Microcircuit', 'Capacitor Ceramic', 'Assembly')
        - **Environment**: Environmental code (GB, GF, GM, etc.)
        - **Temp_C**: Operating temperature in Celsius
        - **Method**: SR-332 Method (I, II, or III)
        - **Parent**: (Optional) Parent assembly name
        """)
    else:
        model = st.session_state.model
        
        tab1, tab2, tab3, tab4 = st.tabs(["📈 Overview", "🔗 RBD Diagram", "📋 Details", "📊 Reliability Review"])
        
        with tab1:
            st.header("Reliability Overview")
            
            top_level_items = model.get_top_level_items()
            total_failure_rate = sum(model.get_failure_rate(k) for k in top_level_items) if top_level_items else 0.0
            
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
            
            # Diagnostic: Show hierarchy breakdown
            st.subheader("🔍 Hierarchy Verification")
            with st.expander("Click to verify calculations", expanded=True):
                for level in sorted(model.level_items.keys()):
                    items_at_level = model.level_items[level]
                    total_at_level = sum(model.get_failure_rate(k) for k in items_at_level)
                    st.markdown(f"**Level {level}:** {len(items_at_level)} item(s), Total: {total_at_level:.2f} FITs")
                    
                    # Show children count for each item
                    for key in items_at_level:
                        comp = model.components[key]
                        fr = model.get_failure_rate(key)
                        child_count = len(model.children.get(key, []))
                        has_children = child_count > 0
                        child_info = f" ({child_count} children)" if has_children else " (leaf component)"
                        st.markdown(f"  - {comp.name}: {fr:.2f} FITs{child_info}")
                    
                    if level < max(model.level_items.keys()):
                        st.markdown("")
            
            # Top level breakdown
            top_level = min(model.level_items.keys()) if model.level_items else 1
            st.subheader(f"Level {top_level} Items (Top Level)")
            level1_data = []
            for key in top_level_items:
                comp = model.components[key]
                fr = model.get_failure_rate(key)
                child_count = len(model.children.get(key, []))
                level1_data.append({
                    'Item': comp.name,
                    'Part Number': comp.part_number,
                    'Children': child_count,
                    'Failure Rate (FITs)': fr,
                    'MTTF (years)': (1e9 / fr / 8760) if fr > 0 else 0
                })
            
            if level1_data:
                st.dataframe(pd.DataFrame(level1_data), use_container_width=True)
        
        with tab2:
            st.header("Reliability Block Diagram")
            
            # Level selector for RBD
            available_levels = sorted(model.level_items.keys())
            
            col1, col2 = st.columns(2)
            
            with col1:
                # Default to Level 0, fallback to Level 1 if Level 0 doesn't exist
                default_level_index = 0 if 0 in available_levels else (1 if 1 in available_levels else 0)
                
                selected_level = st.selectbox(
                    "Select Level",
                    options=available_levels,
                    index=default_level_index,
                    help="Select the hierarchy level to view. RBD will show this level and one level below (1 level deep)."
                )
            
            with col2:
                # Get items at selected level
                items_at_level = model.level_items.get(selected_level, [])
                if items_at_level:
                    # Create display names for dropdown
                    item_options = {}
                    for key in items_at_level:
                        comp = model.components[key]
                        display_name = f"{comp.name} ({comp.part_number})"
                        item_options[display_name] = key
                    
                    selected_item_display = st.selectbox(
                        "Select Component",
                        options=[''] + list(item_options.keys()),
                        help="Select a specific component to view its RBD"
                    )
                    
                    selected_item_key = item_options.get(selected_item_display) if selected_item_display else None
                else:
                    st.info(f"No items found at Level {selected_level}")
                    selected_item_key = None
            
            # Auto-select first Level 0 component by default
            if selected_level == 0 and not selected_item_key and items_at_level:
                selected_item_key = items_at_level[0]
            
            if selected_item_key:
                # Show RBD for selected component
                comp = model.components[selected_item_key]
                st.markdown(f"**Viewing RBD for: {comp.name} ({comp.part_number})**")
                
                # Only show selected level and one level below (1 level deep)
                max_level = max(model.level_items.keys())
                next_level = selected_level + 1
                levels_to_show = [selected_level]
                if next_level <= max_level:
                    levels_to_show.append(next_level)
                
                fig = create_rbd_for_component(model, selected_item_key, levels_to_show)
                st.pyplot(fig)
                plt.close()
            elif selected_level is not None:
                st.info("Please select a component from the dropdown above")
        
        with tab3:
            st.header("Component Details")
            
            # Global parameter editing
            st.subheader("⚙️ Global Parameter Settings")
            col1, col2, col3 = st.columns(3)
            
            defaults = st.session_state.get('defaults', {'Environment': 'GB', 'Temperature': 25.0, 'Method': 'I'})
            
            with col1:
                global_env = st.selectbox("Set Environment for All", 
                    ['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'],
                    index=['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'].index(defaults.get('Environment', 'GB')))
            with col2:
                global_temp = st.number_input("Set Temperature for All (°C)", 
                    value=defaults.get('Temperature', 25.0),
                    min_value=-40.0, max_value=150.0, step=1.0)
            with col3:
                global_method = st.selectbox("Set Method for All",
                    ['I', 'II', 'III'],
                    index=['I', 'II', 'III'].index(defaults.get('Method', 'I')))
            
            if st.button("Apply to All Components"):
                for key, comp in model.components.items():
                    comp.update_parameters(env=global_env, temp=global_temp, method=global_method)
                st.session_state.defaults = {'Environment': global_env, 'Temperature': global_temp, 'Method': global_method}
                st.success("✅ Parameters updated for all components!")
                st.rerun()
            
            st.markdown("---")
            
            # Filter by level
            levels = sorted(model.level_items.keys())
            selected_levels = st.multiselect("Filter by Level", levels, default=levels)
            
            all_data = []
            for key, comp in model.components.items():
                if comp.level in selected_levels:
                    fr = model.get_failure_rate(key)
                    has_children = key in model.children and len(model.children[key]) > 0
                    
                    # Calculate reliability metrics
                    mttf_hours = (1e9 / fr) if fr > 0 else 0
                    mttf_years = (mttf_hours / 8760) if mttf_hours > 0 else 0
                    reliability_1yr = np.exp(-fr * 8760 / 1e9) if fr > 0 else 1.0
                    reliability_5yr = np.exp(-fr * 5 * 8760 / 1e9) if fr > 0 else 1.0
                    reliability_10yr = np.exp(-fr * 10 * 8760 / 1e9) if fr > 0 else 1.0
                    
                    all_data.append({
                        'Level': comp.level,
                        'Name': comp.name,
                        'Part Number': comp.part_number,
                        'Category': comp.category,
                        'Quantity': comp.quantity,
                        'Unit': comp.unit,
                        'Environment': comp.environment,
                        'Temperature (°C)': comp.temperature,
                        'Method': comp.method,
                        'Has Children': 'Yes' if has_children else 'No',
                        'Failure Rate (FITs)': f"{fr:.2f}",
                        'MTTF (hours)': f"{mttf_hours:,.0f}" if mttf_hours > 0 else "N/A",
                        'MTTF (years)': f"{mttf_years:.2f}" if mttf_years > 0 else "N/A",
                        'Reliability 1yr (%)': f"{reliability_1yr*100:.2f}",
                        'Reliability 5yr (%)': f"{reliability_5yr*100:.2f}",
                        'Reliability 10yr (%)': f"{reliability_10yr*100:.2f}"
                    })
            
            if all_data:
                df_details = pd.DataFrame(all_data)
                
                # Editable dataframe for parameter changes
                st.subheader("Edit Component Parameters")
                st.markdown("Select components to update their Environment, Temperature, or Method:")
                
                # Component selector
                component_options = {f"{d['Name']} ({d['Part Number']})": key 
                                   for key, d in zip([k for k, c in model.components.items() 
                                                     if c.level in selected_levels], all_data)}
                
                selected_component_name = st.selectbox("Select Component to Edit", [''] + list(component_options.keys()))
                
                if selected_component_name:
                    selected_key = component_options[selected_component_name]
                    selected_comp = model.components[selected_key]
                    
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        new_env = st.selectbox("Environment", 
                            ['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'],
                            index=['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'].index(selected_comp.environment) 
                            if selected_comp.environment in ['GB', 'GF', 'GM', 'NS', 'NU', 'AIC', 'AIF', 'AUC', 'AUF', 'ARW', 'SF', 'MF'] else 0)
                    with col2:
                        new_temp = st.number_input("Temperature (°C)", 
                            value=selected_comp.temperature, min_value=-40.0, max_value=150.0, step=1.0)
                    with col3:
                        new_method = st.selectbox("Method",
                            ['I', 'II', 'III'],
                            index=['I', 'II', 'III'].index(selected_comp.method) if selected_comp.method in ['I', 'II', 'III'] else 0)
                    
                    if st.button("Update This Component"):
                        selected_comp.update_parameters(env=new_env, temp=new_temp, method=new_method)
                        st.success("✅ Component updated!")
                        st.rerun()
                
                st.markdown("---")
                
                # Component Breakdown Viewer
                st.subheader("🔍 Component Breakdown Viewer")
                st.markdown("Select a component to see its children and their failure rates:")
                
                # Component selector for breakdown
                breakdown_options = {f"{comp.name} ({comp.part_number}) - Level {comp.level}": key 
                                   for key, comp in model.components.items() 
                                   if comp.level in selected_levels}
                
                selected_breakdown_name = st.selectbox("Select Component to View Breakdown", 
                                                      [''] + list(breakdown_options.keys()),
                                                      key="breakdown_selector")
                
                if selected_breakdown_name:
                    breakdown_key = breakdown_options[selected_breakdown_name]
                    breakdown_comp = model.components[breakdown_key]
                    breakdown_fr = model.get_failure_rate(breakdown_key)
                    breakdown_children = model.children.get(breakdown_key, [])
                    
                    # Show component info
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        st.metric("Component Failure Rate", f"{breakdown_fr:.2f} FITs")
                    with col2:
                        st.metric("Number of Children", len(breakdown_children))
                    with col3:
                        st.metric("Component Level", breakdown_comp.level)
                    
                    if breakdown_children:
                        st.markdown(f"**Children of {breakdown_comp.name} ({breakdown_comp.part_number}):**")
                        
                        # Calculate sum of children
                        children_sum = sum(model.get_failure_rate(child_key) for child_key in breakdown_children)
                        
                        # Show breakdown table
                        breakdown_data = []
                        for child_key in breakdown_children:
                            child_comp = model.components[child_key]
                            child_fr = model.get_failure_rate(child_key)
                            child_has_children = child_key in model.children and len(model.children[child_key]) > 0
                            
                            breakdown_data.append({
                                'Level': child_comp.level,
                                'Name': child_comp.name,
                                'Part Number': child_comp.part_number,
                                'Category': child_comp.category,
                                'Quantity': child_comp.quantity,
                                'Has Children': 'Yes' if child_has_children else 'No',
                                'Failure Rate (FITs)': child_fr,
                                'Contribution (%)': (child_fr / breakdown_fr * 100) if breakdown_fr > 0 else 0
                            })
                        
                        breakdown_df = pd.DataFrame(breakdown_data)
                        st.dataframe(breakdown_df, use_container_width=True)
                        
                        # Verification
                        st.markdown("---")
                        col1, col2 = st.columns(2)
                        with col1:
                            st.info(f"**Sum of Children:** {children_sum:.2f} FITs")
                        with col2:
                            diff = abs(breakdown_fr - children_sum)
                            if diff < 0.01:
                                st.success(f"✅ **Match!** Difference: {diff:.4f} FITs")
                            else:
                                st.warning(f"⚠️ **Mismatch!** Difference: {diff:.2f} FITs")
                    else:
                        st.info(f"{breakdown_comp.name} is a leaf component (no children). Its failure rate is calculated from Telcordia SR-332.")
                        st.markdown(f"**Component Details:**")
                        st.markdown(f"- Category: {breakdown_comp.category}")
                        st.markdown(f"- Quantity: {breakdown_comp.quantity}")
                        st.markdown(f"- Environment: {breakdown_comp.environment}")
                        st.markdown(f"- Temperature: {breakdown_comp.temperature}°C")
                        st.markdown(f"- Method: {breakdown_comp.method}")
                        st.markdown(f"- Base Failure Rate: {breakdown_comp.failure_rate:.2f} FITs")
                
                st.markdown("---")
                st.subheader("Component Details Table")
                st.dataframe(df_details, use_container_width=True)
                
                # Summary by level
                st.subheader("Summary by Level")
                level_summary = []
                for level in selected_levels:
                    level_items = [d for d in all_data if d['Level'] == level]
                    if level_items:
                        total_fr = sum(float(d['Failure Rate (FITs)']) for d in level_items)
                        avg_mttf = np.mean([float(d['MTTF (years)']) for d in level_items if d['MTTF (years)'] != 'N/A'])
                        avg_rel_1yr = np.mean([float(d['Reliability 1yr (%)']) for d in level_items])
                        
                        level_summary.append({
                            'Level': level,
                            'Number of Items': len(level_items),
                            'Total Failure Rate (FITs)': f"{total_fr:.2f}",
                            'Avg MTTF (years)': f"{avg_mttf:.2f}" if avg_mttf > 0 else "N/A",
                            'Avg Reliability 1yr (%)': f"{avg_rel_1yr:.2f}"
                        })
                
                if level_summary:
                    st.dataframe(pd.DataFrame(level_summary), use_container_width=True)
            else:
                st.info("No components match the filter")
        
        with tab4:
            st.header("📊 Reliability Review & Recommendations")
            st.markdown("Generate a comprehensive reliability review with actionable recommendations for improvement.")
            
            if st.button("🔍 Generate Reliability Review", type="primary"):
                with st.spinner("Analyzing reliability data and generating recommendations..."):
                    recommendations = generate_reliability_recommendations(model)
                    
                    # Display the report
                    st.subheader("Reliability Review Report")
                    st.markdown("---")
                    
                    # Show report in expandable sections
                    st.text_area(
                        "Full Report (Select All to Copy)",
                        value=recommendations,
                        height=600,
                        help="Select all text (Ctrl+A) and copy (Ctrl+C) to use this report"
                    )
                    
                    # Also show formatted version
                    st.markdown("---")
                    st.subheader("Formatted Report Preview")
                    with st.expander("Click to view formatted report", expanded=True):
                        # Split report into sections for better display
                        sections = recommendations.split("=" * 80)
                        for i, section in enumerate(sections):
                            if section.strip():
                                st.markdown(f"```\n{section.strip()}\n```")
                    
                    # Download button
                    st.download_button(
                        label="📥 Download Report as Text File",
                        data=recommendations,
                        file_name=f"reliability_review_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.txt",
                        mime="text/plain"
                    )

if __name__ == "__main__":
    main()
