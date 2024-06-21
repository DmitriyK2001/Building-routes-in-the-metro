import fire

from metro.infer import infer

def main():
    fire.Fire(
        {
            "infer": infer
        }
    )


if __name__ == "__main__":
    main()