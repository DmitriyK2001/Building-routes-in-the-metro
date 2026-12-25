import fire

from metro.infer import infer, infer_gui, infer_web
from metro.map_ui import infer_map

def main():
    fire.Fire(
        {   
            "infer": infer,
            #"infer_gui": infer_gui,
            "infer_web": infer_web,
            "infer_map": infer_map
        }
    )


if __name__ == "__main__":
    main()
