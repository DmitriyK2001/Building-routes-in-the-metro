import fire

from metro.infer import infer, show_window

def main():
    fire.Fire(
        {   
            "infer": infer,
            "show_window": show_window
        }
    )


if __name__ == "__main__":
    main()