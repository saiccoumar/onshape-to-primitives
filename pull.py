import os
import base64
import requests
import pprint
from dotenv import load_dotenv
import json 

load_dotenv()


ACCESS_KEY = os.getenv("ONSHAPE_ACCESS_KEY")
SECRET_KEY = os.getenv("ONSHAPE_SECRET_KEY")
DOCUMENT_ID = os.getenv("DOCUMENT_ID")
WORKSPACE_ID = os.getenv("WORKSPACE_ID")
ELEMENT_ID = os.getenv("ELEMENT_ID")

if not ACCESS_KEY or not SECRET_KEY:
    raise ValueError("Onshape credentials not found in .env")

if not DOCUMENT_ID or not WORKSPACE_ID or not ELEMENT_ID:
    raise ValueError("Document/Workspace/Element IDs not found in .env")
BASE_URL = "https://cad.onshape.com/api/v6"


def get_auth_headers():
    auth_str = f"{ACCESS_KEY}:{SECRET_KEY}"
    auth_bytes = auth_str.encode("utf-8")
    auth_b64 = base64.b64encode(auth_bytes).decode("utf-8")
    return {
        "Authorization": f"Basic {auth_b64}",
        "Accept": "application/json",
        "Content-Type": "application/json"
    }


def fetch_json(url):
    """Fetch JSON from URL with error handling"""
    try:
        resp = requests.get(url, headers=get_auth_headers())
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        print(f"Error fetching {url}: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Response: {e.response.text}")
        raise


def get_part_bounding_box(document_id, workspace_id, element_id, part_id):
    """
    Get the bounding box for a part using the boundingboxes endpoint.
    Returns lowX, lowY, lowZ, highX, highY, highZ
    """
    url = f"{BASE_URL}/parts/d/{document_id}/w/{workspace_id}/e/{element_id}/partid/{part_id}/boundingboxes"
    try:
        data = fetch_json(url)
        
        # Extract bounding box coordinates
        low_x = data.get("lowX")
        low_y = data.get("lowY")
        low_z = data.get("lowZ")
        high_x = data.get("highX")
        high_y = data.get("highY")
        high_z = data.get("highZ")
        
        if any(v is None for v in [low_x, low_y, low_z, high_x, high_y, high_z]):
            print(f"Warning: Incomplete bounding box data for part {part_id}")
            return None
        
        # Calculate dimensions
        dx = high_x - low_x
        dy = high_y - low_y
        dz = high_z - low_z
        
        # Calculate center
        cx = (high_x + low_x) / 2
        cy = (high_y + low_y) / 2
        cz = (high_z + low_z) / 2
        
        return {
            "center": {"x": cx, "y": cy, "z": cz},
            "dimensions": {"dx": dx, "dy": dy, "dz": dz},
            "min_corner": {"x": low_x, "y": low_y, "z": low_z},
            "max_corner": {"x": high_x, "y": high_y, "z": high_z}
        }
    except Exception as e:
        print(f"Error getting bounding box for part {part_id}: {e}")
        return None

def extract_boxes():
    """Extract rectangular prism primitives from Onshape parts"""
    
    # 1. List parts in the part studio
    parts_url = f"{BASE_URL}/parts/d/{DOCUMENT_ID}/w/{WORKSPACE_ID}/e/{ELEMENT_ID}"
    print(f"Fetching parts from: {parts_url}")
    
    try:
        parts_data = fetch_json(parts_url)
    except Exception as e:
        print(f"Failed to fetch parts: {e}")
        return []
    
    if not parts_data:
        print("No parts found")
        return []
    
    print(f"\nFound {len(parts_data)} part(s):")
    for p in parts_data:
        print(f"  - {p.get('name', 'Unnamed')} (ID: {p.get('partId', 'N/A')})")
    
    # 2. Extract bounding boxes for each part
    boxes = []
    
    for part in parts_data:
        part_name = part.get("name", "Unnamed")
        part_id = part.get("partId")
        
        if not part_id:
            print(f"Skipping part {part_name}: no partId")
            continue
        
        print(f"\nProcessing part: {part_name}")
        
        # Get bounding box
        bbox_data = get_part_bounding_box(DOCUMENT_ID, WORKSPACE_ID, ELEMENT_ID, part_id)
        
        if not bbox_data:
            print(f"  Warning: Could not extract bounding box for {part_name}")
            continue
        
        # Create box primitive
        box = {
            "name": part_name,
            "part_id": part_id,
            # Position (center of bounding box)
            "x": bbox_data["center"]["x"],
            "y": bbox_data["center"]["y"],
            "z": bbox_data["center"]["z"],
            # Dimensions (full width/height/depth)
            "dx": bbox_data["dimensions"]["dx"],
            "dy": bbox_data["dimensions"]["dy"],
            "dz": bbox_data["dimensions"]["dz"],
            # Rotation (assuming axis-aligned for now)
            "roll": 0.0,
            "pitch": 0.0,
            "yaw": 0.0,
            # Additional info for debugging
            "min_corner": bbox_data["min_corner"],
            "max_corner": bbox_data["max_corner"]
        }
        
        boxes.append(box)
        print(f"    Extracted box: {box['dx']:.6f} × {box['dy']:.6f} × {box['dz']:.6f} m")
        print(f"    Center: ({box['x']:.6f}, {box['y']:.6f}, {box['z']:.6f})")
    
    return boxes

if __name__ == "__main__":
    print("Onshape Rectangular Prism Extractor")
    
    boxes = extract_boxes()
    
    print("\n" + "=" * 80)
    print(f"Extraction complete: {len(boxes)} box(es) extracted")
    print("=" * 80)
    
    if boxes:
        print("\nExtracted boxes:")
        pprint.pprint(boxes, width=120)
        
        # Save to JSON file
        output_file = "onshape_boxes.json"
        with open(output_file, 'w') as f:
            json.dump(boxes, f, indent=2)
        print(f"\n✓ Saved to {output_file}")
        
        # Also create a simplified version without debug info
        simple_boxes = []
        for box in boxes:
            simple_boxes.append({
                "name": box["name"],
                "x": box["x"],
                "y": box["y"],
                "z": box["z"],
                "dx": box["dx"],
                "dy": box["dy"],
                "dz": box["dz"],
                "roll": box["roll"],
                "pitch": box["pitch"],
                "yaw": box["yaw"]
            })
        
        simple_output_file = "onshape_boxes_simple.json"
        with open(simple_output_file, 'w') as f:
            json.dump(simple_boxes, f, indent=2)
        print(f"Saved simplified version to {simple_output_file}")
    else:
        print("\nNo boxes were extracted. Check the warnings above.")