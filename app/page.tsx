import { BlogPosts } from 'app/components/posts'
import Image from 'next/image'
import { getBlogPosts } from './report/utils'


export default function Page() {

  let post = getBlogPosts().find((post) => post.slug === "week2")
  console.log(post?.metadata);

  return (
    <section>
      <h1 className="mb-8 text-2xl font-semibold tracking-tighter">
        {post?.metadata.title}
      </h1>
      <div className="mb-4 flex flex-col w-full h-[calc(100vw)] lg:h-[calc(40vw)] lg:flex-row">
        <div className="flex-none relative w-full lg:w-2/3 h-2/3 lg:h-full">
          <Image src={post?.metadata.imagePath ?? "/error.png"} alt="chart" layout="fill" />
        </div>
        <div className="flex-none w-full lg:w-1/3 pl-10 pr-10 mt-4 h-1/3 lg:h-full">
          <ul className="list-disc text-xl mb-10">
            {post?.metadata?.textContent?.map(content => (<li className="mb-4">
              {content}
            </li>))}

            {/* <li className="mb-4">
              ECCC and ECMWF generally agree on slightly below-normal AR activity in Northern CA, near-normal to slightly above-normal AR activity in Central CA, and slightly above-normal to above-normal AR activity in Southern CA during Week 2 (17-23 Mar)
            </li>
            <li>
              NCEP is forecasting below-normal AR activity in Northern CA and slightly below-normal AR activity in Central and Southern CA
            </li> */}
          </ul>
          <div className="border border-white border-solid p-2">
            {post?.metadata.summary}
          </div>
        </div>
      </div>
      {/* <p className="mb-4">
        {`I'm a Vim enthusiast and tab advocate, finding unmatched efficiency in
        Vim's keystroke commands and tabs' flexibility for personal viewing
        preferences. This extends to my support for static typing, where its
        early error detection ensures cleaner code, and my preference for dark
        mode, which eases long coding sessions by reducing eye strain.`}
      </p>
      <div className="my-8">
        <BlogPosts />
      </div> */}
    </section>
  )
}
